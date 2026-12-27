"""Small, model-agnostic contracts for the optional PRBF policies.

The existing dualloop behaviour is the baseline.  Nothing in this module is
enabled implicitly: callers opt in through :class:`PRBFFlags`, and the
original classes remain useable without constructing any PRBF object.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping, Protocol, runtime_checkable


def _frozen_map(value: Mapping[str, Any] | None) -> Mapping[str, Any]:
    return MappingProxyType(dict(value or {}))


@dataclass(frozen=True)
class PRBFFlags:
    """One switch per policy, with F split into F0/F1/F2.

    ``forecast`` is the numeric forecast level: 0 means F0 (the existing
    pause during descend/close), 1 means fixed stage reservations, and 2
    means adaptive reservations.  All switches default off.
    """

    perception: bool = False
    body: bool = False
    router: bool = False
    forecast: int = 0
    shadow: bool = True

    def __post_init__(self) -> None:
        if self.forecast not in (0, 1, 2):
            raise ValueError("forecast must be 0, 1 or 2")

    @property
    def any_enabled(self) -> bool:
        return self.perception or self.body or self.router or self.forecast > 0

    @classmethod
    def from_cli(
        cls, flags: str = "", forecast: str = "off", *, shadow: bool = True
    ) -> "PRBFFlags":
        """Parse the small CLI vocabulary used by ``bench_policy``.

        Examples: ``flags="P,B,R"``, ``flags="none"``,
        ``forecast="fixed"`` and ``forecast="adaptive"``.
        """

        names = {
            token.strip().upper()
            for token in flags.replace(",", " ").split()
            if token.strip()
        }
        unknown = names - {"NONE", "P", "B", "R", "F"}
        if unknown:
            raise ValueError("unknown flags: " + ", ".join(sorted(unknown)))
        levels = {
            "off": 0,
            "f0": 0,
            "fixed": 1,
            "f1": 1,
            "adaptive": 2,
            "f2": 2,
        }
        level = levels.get(str(forecast).strip().lower())
        if level is None:
            raise ValueError("forecast must be off, fixed or adaptive")
        return cls(
            perception="P" in names,
            body="B" in names,
            router="R" in names,
            forecast=level,
            shadow=shadow,
        )


@dataclass(frozen=True)
class HandState:
    occupied: bool | None = None
    held_id: str | None = None
    hand_type: str | None = None
    fresh: bool | None = None


@dataclass(frozen=True)
class StateSnapshot:
    """Immutable, versioned state used by gates and scheduling policies.

    Missing values are intentionally ``None``/empty rather than fabricated
    defaults.  Positions are in the base frame, in metres/radians; quaternion
    field names, if a caller adds one, must state its order explicitly.
    """

    task_id: str
    revision: int
    world_id: str
    branch_id: str
    phase: str
    phase_seq: int
    target_id: str | None = None
    target_rev: int | None = None
    frame_ids: tuple[str, ...] = ()
    observed_ns: int | None = None
    camera_pose_rev: int | None = None
    target_pose: tuple[float, ...] | None = None
    target_uncertainty: float | None = None
    left: HandState = field(default_factory=HandState)
    right: HandState = field(default_factory=HandState)
    leases: tuple[str, ...] = ()
    deadline_ns: int | None = None
    read_versions: Mapping[str, int] = field(default_factory=dict)
    preconditions: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "read_versions", _frozen_map(self.read_versions))
        object.__setattr__(self, "preconditions", _frozen_map(self.preconditions))

    def hand(self, side: str) -> HandState:
        if side == "l":
            return self.left
        if side == "r":
            return self.right
        raise ValueError("side must be 'l' or 'r'")

    def fresh(self, sensor: str) -> bool:
        value = self.preconditions.get("fresh:" + sensor)
        return value is True


@dataclass(frozen=True)
class RequestSpec:
    request_id: str
    kind: str
    read_versions: Mapping[str, int] = field(default_factory=dict)
    write_set: tuple[str, ...] = ()
    deadline_ns: int | None = None
    priority: int = 0
    cancel_token: str | None = None
    required_now: bool = True
    side: str | None = None
    direct_large: bool = False
    min_quality: float = 0.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "read_versions", _frozen_map(self.read_versions))


class Admission(str, Enum):
    ALLOW = "ALLOW"
    PLAN_ONLY = "PLAN_ONLY"
    WAIT = "WAIT"
    REOBSERVE = "REOBSERVE"
    REJECT = "REJECT"


@dataclass(frozen=True)
class AdmissionDecision:
    kind: Admission
    reason: str
    blocking_resource: str | None = None
    wake_event: str | None = None
    expires_ns: int | None = None
    lease_id: str | None = None


@dataclass(frozen=True)
class RouteDecision:
    backend: str | None
    tier: str | None
    alternatives: tuple[str, ...] = ()
    rejected: tuple[tuple[str, str], ...] = ()
    reason: str = ""
    expected_cost_ms: float | None = None


@dataclass(frozen=True)
class ReservationKey:
    """Idempotency key for a forecast reservation."""

    world_id: str
    branch_id: str
    task_id: str
    revision: int
    phase_seq: int
    read_versions: tuple[tuple[str, int], ...]
    resource_type: str

    @classmethod
    def from_state(
        cls,
        state: StateSnapshot,
        request: RequestSpec,
        resource_type: str,
    ) -> "ReservationKey":
        return cls(
            state.world_id,
            state.branch_id,
            state.task_id,
            state.revision,
            state.phase_seq,
            tuple(sorted(request.read_versions.items())),
            resource_type,
        )

    def matches(self, state: StateSnapshot, request: RequestSpec) -> bool:
        return (
            self.world_id == state.world_id
            and self.branch_id == state.branch_id
            and self.task_id == state.task_id
            and self.revision == state.revision
            and self.phase_seq == state.phase_seq
            and self.read_versions == tuple(sorted(request.read_versions.items()))
        )


@runtime_checkable
class IStateProvider(Protocol):
    def snapshot(self) -> StateSnapshot: ...


@runtime_checkable
class IPerceptionGate(Protocol):
    def evaluate(self, observation: Any, *, required_fresh: bool = False) -> Any: ...

    def record_full(self, observation: Any) -> None: ...


@runtime_checkable
class IBodyAdmission(Protocol):
    def check(
        self, request: RequestSpec, state: StateSnapshot, *, now_ns: int
    ) -> AdmissionDecision: ...

    def commit(
        self, request: RequestSpec, state: StateSnapshot, *, now_ns: int
    ) -> AdmissionDecision: ...


@runtime_checkable
class IModelRouter(Protocol):
    def choose(self, request: RequestSpec, state: StateSnapshot) -> RouteDecision: ...


@runtime_checkable
class IResourceForecaster(Protocol):
    def predict(self, state: StateSnapshot, *, now_ns: int) -> Any: ...


@runtime_checkable
class IResourceManager(Protocol):
    def acquire_all(
        self, holder: str, resources: tuple[str, ...], *, now_ns: int, ttl_ns: int | None
    ) -> tuple[bool, str | None]: ...

    def release(self, holder: str, *, confirm: bool = True) -> bool: ...
