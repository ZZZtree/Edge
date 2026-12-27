"""B: explicit body/resource admission and atomic leases.

B is an early filter for obviously invalid work.  It does not replace the
MotionRuntime's IK, collision, trajectory validation or physical preview.
All resources are data/config driven; no model or robot-joint names live
inside the gate.
"""

from __future__ import annotations

import time
from threading import RLock
from functools import wraps

def synchronized(fn):
    @wraps(fn)
    def call(self,*args,**kw):
        with self._lock:
            return fn(self,*args,**kw)
    return call

from dataclasses import dataclass, field, replace
from typing import Any, Mapping

from .contracts import Admission, AdmissionDecision, RequestSpec, StateSnapshot


def _now() -> int:
    return time.monotonic_ns()


@dataclass(frozen=True)
class SkillRequirement:
    skill: str
    resources: tuple[str, ...] = ()
    fresh_sensors: tuple[str, ...] = ()
    required: tuple[tuple[str, Any], ...] = ()
    allow_plan_only: bool = True


@dataclass
class Lease:
    holder: str
    resources: tuple[str, ...]
    acquired_ns: int
    expires_ns: int | None
    pending_release: bool = False


class LeaseManager:
    """Atomic logical resource leases.

    A timeout or a request to release moves a lease to pending release.  Its
    resources remain blocked until the caller confirms that the executor has
    stopped and the space is free (``release(..., confirm=True)``).
    """

    def __init__(self, now_ns: int | None = None):
        self._lock = RLock()
        self._leases: dict[str, Lease] = {}
        self._owners: dict[str, str] = {}
        self._clock = now_ns

    def _time(self, now_ns: int | None) -> int:
        return _now() if now_ns is None else now_ns

    @synchronized
    def blocking(self, resources: tuple[str, ...], holder: str | None = None) -> str | None:
        for resource in resources:
            owner = self._owners.get(resource)
            if owner is not None and owner != holder:
                return resource
        return None

    @synchronized
    def acquire_all(
        self,
        holder: str,
        resources: tuple[str, ...],
        *,
        now_ns: int | None = None,
        ttl_ns: int | None = None,
    ) -> tuple[bool, str | None]:
        now = self._time(now_ns)
        wanted = tuple(dict.fromkeys(resources))
        existing = self._leases.get(holder)
        if existing is not None:
            if self.validate(holder,now_ns=now) != "ok":
                return False, "pending_release"
            if existing.resources == wanted:
                return True, None
            return False, "holder_already_active"
        block = self.blocking(wanted, holder)
        if block is not None:
            return False, block
        expires = None if ttl_ns is None else now + ttl_ns
        self._leases[holder] = Lease(holder, wanted, now, expires)
        for resource in wanted:
            self._owners[resource] = holder
        return True, None

    @synchronized
    def validate(self, holder: str, *, now_ns: int | None = None) -> str:
        now = self._time(now_ns)
        lease = self._leases.get(holder)
        if lease is None:
            return "missing"
        if lease.pending_release:
            return "pending_release"
        if lease.expires_ns is not None and now >= lease.expires_ns:
            lease.pending_release = True
            return "expired"
        return "ok"

    @synchronized
    def expire(self, *, now_ns: int | None = None) -> list[str]:
        now = self._time(now_ns)
        changed: list[str] = []
        for holder, lease in self._leases.items():
            if (
                not lease.pending_release
                and lease.expires_ns is not None
                and now >= lease.expires_ns
            ):
                lease.pending_release = True
                changed.append(holder)
        return changed

    @synchronized
    def request_release(self, holder: str) -> bool:
        lease = self._leases.get(holder)
        if lease is None:
            return False
        lease.pending_release = True
        return True

    @synchronized
    def release(self, holder: str, *, confirm: bool = True) -> bool:
        """``confirm=False`` only marks pending; resources stay blocked."""

        lease = self._leases.get(holder)
        if lease is None:
            return False
        if not confirm:
            lease.pending_release = True
            return True
        for resource in lease.resources:
            if self._owners.get(resource) == holder:
                self._owners.pop(resource, None)
        self._leases.pop(holder, None)
        return True

    @synchronized
    def snapshot(self) -> dict[str, Any]:
        return {
            "leases": {
                holder: {
                    "resources": list(lease.resources),
                    "expires_ns": lease.expires_ns,
                    "pending_release": lease.pending_release,
                }
                for holder, lease in self._leases.items()
            },
            "owners": dict(self._owners),
        }


class BodyGate:
    def __init__(
        self,
        requirements: Mapping[str, SkillRequirement] | None = None,
        *,
        leases: LeaseManager | None = None,
    ):
        self.requirements = dict(requirements or {})
        self.leases = leases or LeaseManager()

    def requirement(self, request: RequestSpec) -> SkillRequirement | None:
        return self.requirements.get(request.kind)

    def check(
        self,
        request: RequestSpec,
        state: StateSnapshot,
        *,
        now_ns: int | None = None,
    ) -> AdmissionDecision:
        """Pure admission decision; does not allocate resources."""

        req = self.requirement(request)
        if req is None:
            return AdmissionDecision(Admission.REJECT, "unknown_skill")
        if request.deadline_ns is not None and now_ns is not None:
            if now_ns > request.deadline_ns:
                return AdmissionDecision(Admission.REJECT, "deadline_exceeded")
        for sensor in req.fresh_sensors:
            if not state.fresh(sensor):
                return AdmissionDecision(
                    Admission.REOBSERVE,
                    "stale_or_unknown:" + sensor,
                    wake_event="sensor:" + sensor,
                )
        for key, expected in req.required:
            if key not in state.preconditions:
                return AdmissionDecision(
                    Admission.REOBSERVE,
                    "unknown_precondition:" + key,
                    wake_event="state:" + key,
                )
            if state.preconditions[key] != expected:
                return AdmissionDecision(
                    Admission.PLAN_ONLY if req.allow_plan_only else Admission.REJECT,
                    "precondition_failed:" + key,
                    wake_event="state:" + key,
                )
        for key, version in request.read_versions.items():
            current = state.read_versions.get(key)
            if current is None:
                return AdmissionDecision(
                    Admission.REOBSERVE,
                    "unknown_read_version:" + key,
                    wake_event="read:" + key,
                )
            if current != version:
                return AdmissionDecision(
                    Admission.REOBSERVE,
                    "read_version_mismatch:" + key,
                    wake_event="read:" + key,
                )
        demand = tuple(dict.fromkeys(req.resources + request.write_set))
        block = self.leases.blocking(demand, holder=request.request_id)
        if block is not None:
            return AdmissionDecision(
                Admission.WAIT,
                "resource_busy",
                blocking_resource=block,
                wake_event="lease:" + block,
            )
        return AdmissionDecision(Admission.ALLOW, "ok")

    def acquire(
        self,
        request: RequestSpec,
        state: StateSnapshot,
        *,
        now_ns: int | None = None,
        ttl_ns: int | None = None,
    ) -> AdmissionDecision:
        """Check then acquire all resources atomically."""

        decision = self.check(request, state, now_ns=now_ns)
        if decision.kind is not Admission.ALLOW:
            return decision
        req = self.requirements[request.kind]
        demand = tuple(dict.fromkeys(req.resources + request.write_set))
        ok, blocking = self.leases.acquire_all(
            request.request_id, demand, now_ns=now_ns, ttl_ns=ttl_ns
        )
        if not ok:
            return AdmissionDecision(
                Admission.WAIT,
                "resource_busy",
                blocking_resource=blocking,
                wake_event="lease:" + str(blocking),
            )
        return replace(decision, lease_id=request.request_id)

    def commit(
        self,
        request: RequestSpec,
        state: StateSnapshot,
        *,
        now_ns: int | None = None,
    ) -> AdmissionDecision:
        """Revalidate read versions and the lease immediately before submitting."""

        decision = self.check(request, state, now_ns=now_ns)
        if decision.kind is not Admission.ALLOW:
            return decision
        status = self.leases.validate(request.request_id, now_ns=now_ns)
        if status != "ok":
            return AdmissionDecision(
                Admission.WAIT,
                "lease_" + status,
                wake_event="lease:" + request.request_id,
            )
        return decision

    def release(self, holder: str, *, confirm: bool = True) -> bool:
        return self.leases.release(holder, confirm=confirm)
