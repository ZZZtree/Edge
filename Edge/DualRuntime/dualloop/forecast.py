"""F: wall-clock physical-stage prediction and preparation windows.

The forecaster predicts when to start preparing the *next* stage from the
observed progress of the current stage.  It never promotes a predicted
physical outcome into fact and never performs a device/model call itself.
F0 is the original behaviour, F1 uses fixed offsets, and F2 uses observed
stage/queue/setup histories.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Mapping

from .contracts import ReservationKey, RequestSpec, StateSnapshot


@dataclass(frozen=True)
class ForecastConfig:
    guard_ns: int = 0
    warmup_samples: int = 30
    max_samples: int = 256
    remaining_quantile: float = 0.10
    queue_quantile: float = 0.95
    setup_quantile: float = 0.95
    # Preparation instant relative to the current stage's start, keyed by the
    # upcoming (next) stage name.
    fixed_offsets_ns: Mapping[str, int] = field(default_factory=dict)
    # Passive shadow mapping used by Engine.phase: current stage -> likely next.
    next_stage: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ForecastPlan:
    should_prepare: bool
    stage: str
    mode: int
    source_stage: str | None = None
    start_at_ns: int | None = None
    remaining_ns: int | None = None
    queue_ns: int | None = None
    setup_ns: int | None = None
    guard_ns: int = 0
    reason: str = ""
    fallback_from: int | None = None


def _quantile(values: list[int], q: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    # Nearest-rank quantile, preserving an actual observed sample.
    index = min(len(ordered) - 1, max(0, math.ceil(q * len(ordered)) - 1))
    return ordered[index]


class StageForecaster:
    def __init__(self, config: ForecastConfig | None = None):
        self.config = config or ForecastConfig()
        self.stage_ns: dict[str, deque[int]] = {}
        # Keyed by the stage being prepared.  The empty key is a shared
        # fallback used when a caller has no stage-specific history yet.
        self.queue_ns: dict[str, deque[int]] = {}
        self.setup_ns: dict[str, deque[int]] = {}

    def _deck(self, table: dict[str, deque[int]], key: str) -> deque[int]:
        return table.setdefault(key, deque(maxlen=self.config.max_samples))

    def observe_stage(self, stage: str, duration_ns: int) -> None:
        if duration_ns < 0:
            raise ValueError("duration must be non-negative")
        self._deck(self.stage_ns, stage).append(int(duration_ns))

    def observe_queue(self, ns: int, *, stage: str = "") -> None:
        if ns < 0:
            raise ValueError("queue must be non-negative")
        self._deck(self.queue_ns, stage).append(int(ns))

    def observe_setup(self, ns: int, *, stage: str = "") -> None:
        if ns < 0:
            raise ValueError("setup must be non-negative")
        self._deck(self.setup_ns, stage).append(int(ns))

    def clear(self) -> None:
        self.stage_ns.clear()
        self.queue_ns.clear()
        self.setup_ns.clear()

    def _samples(self, table: dict[str, deque[int]], stage: str) -> list[int]:
        values = list(table.get(stage, ()))
        if not values:
            values = list(table.get("", ()))
        return values

    def _fixed(
        self,
        current_stage: str,
        next_stage: str,
        phase_started_ns: int,
        now_ns: int,
        mode: int,
    ) -> ForecastPlan:
        offset = self.config.fixed_offsets_ns.get(next_stage)
        if offset is None:
            return ForecastPlan(
                False,
                next_stage,
                mode,
                source_stage=current_stage,
                reason="no_fixed_offset",
            )
        start = phase_started_ns + int(offset)
        # If the fixed point is already past, do not backdate a reservation.
        start = max(start, now_ns)
        return ForecastPlan(
            True,
            next_stage,
            mode,
            source_stage=current_stage,
            start_at_ns=start,
            guard_ns=self.config.guard_ns,
            reason="fixed_stage_offset",
        )

    def predict(
        self,
        current_stage: str,
        next_stage: str,
        *,
        phase_started_ns: int,
        now_ns: int,
        mode: int,
    ) -> ForecastPlan:
        """Return when to begin preparing ``next_stage``.

        ``mode`` is 0/F0 (disabled), 1/F1 (fixed), or 2/F2 (adaptive).
        The caller is responsible for mapping a returned plan to the actual
        resource kind and for checking authority/version before activation.
        """
        if mode not in (0, 1, 2):
            raise ValueError("mode must be 0, 1 or 2")
        if now_ns < phase_started_ns:
            raise ValueError("now precedes phase start")
        if mode == 0:
            return ForecastPlan(
                False, next_stage, 0, source_stage=current_stage, reason="f0_disabled"
            )
        if mode == 1:
            return self._fixed(
                current_stage, next_stage, phase_started_ns, now_ns, 1
            )

        durations = list(self.stage_ns.get(current_stage, ()))
        qs = self._samples(self.queue_ns, next_stage)
        ss = self._samples(self.setup_ns, next_stage)
        if (
            len(durations) < self.config.warmup_samples
            or len(qs) < self.config.warmup_samples
            or len(ss) < self.config.warmup_samples
        ):
            fallback = self._fixed(
                current_stage, next_stage, phase_started_ns, now_ns, 2
            )
            return ForecastPlan(
                fallback.should_prepare,
                next_stage,
                2,
                source_stage=current_stage,
                start_at_ns=fallback.start_at_ns,
                guard_ns=fallback.guard_ns,
                reason="insufficient_samples:" + fallback.reason,
                fallback_from=1,
            )

        total = _quantile(durations, self.config.remaining_quantile)
        queue = _quantile(qs, self.config.queue_quantile)
        setup = _quantile(ss, self.config.setup_quantile)
        assert total is not None and queue is not None and setup is not None
        elapsed = now_ns - phase_started_ns
        remaining = max(0, total - elapsed)
        lead = remaining - queue - setup - self.config.guard_ns
        start = now_ns + max(0, lead)
        return ForecastPlan(
            True,
            next_stage,
            2,
            source_stage=current_stage,
            start_at_ns=start,
            remaining_ns=remaining,
            queue_ns=queue,
            setup_ns=setup,
            guard_ns=self.config.guard_ns,
            reason="adaptive_p10_queue_setup_guard",
        )


@dataclass
class Reservation:
    key: ReservationKey
    created_ns: int
    expires_ns: int | None
    bytes: int = 0
    state: str = "reserved"
    activated_ns: int | None = None
    released_ns: int | None = None
    wasted_ns: int = 0


class ReservationManager:
    """In-memory soft reservation ledger for F shadow/lifecycle tests.

    It deliberately does not allocate GPU/CPU by itself.  A later adapter
    must tie activation/release to the EdgeHarness lease manager; this class
    tracks idempotency, expiry, version invalidation and waste.
    """

    def __init__(self):
        self._reservations: dict[ReservationKey, Reservation] = {}
        self.activated = 0
        self.released = 0
        self.expired = 0
        self.invalidated = 0
        self.wasted = 0

    def _expire_one(self, reservation: Reservation, now_ns: int) -> None:
        if reservation.state in ("reserved", "active") and (
            reservation.expires_ns is not None and now_ns >= reservation.expires_ns
        ):
            reservation.state = "expired"
            reservation.released_ns = now_ns
            reservation.wasted_ns = max(0, now_ns - reservation.created_ns)
            self.expired += 1
            self.wasted += reservation.wasted_ns

    def reserve(
        self,
        key: ReservationKey,
        *,
        now_ns: int,
        ttl_ns: int | None = None,
        bytes: int = 0,
    ) -> Reservation:
        existing = self._reservations.get(key)
        if existing is not None:
            self._expire_one(existing, now_ns)
            if existing.state in ("reserved", "active"):
                return existing
        expires = None if ttl_ns is None else now_ns + ttl_ns
        reservation = Reservation(key, now_ns, expires, bytes)
        self._reservations[key] = reservation
        return reservation

    def activate(self, key: ReservationKey, *, now_ns: int) -> bool:
        r = self._reservations.get(key)
        if r is None:  # unknown keys are not silently accepted
            return False
        self._expire_one(r, now_ns)
        if r.state != "reserved":
            return False
        r.state = "active"
        r.activated_ns = now_ns
        self.activated += 1
        return True

    def release(
        self, key: ReservationKey, *, now_ns: int, activated: bool = True
    ) -> bool:
        r = self._reservations.get(key)
        if r is None:
            return False
        self._expire_one(r, now_ns)
        if r.state not in ("reserved", "active"):
            return False
        if not activated or r.state == "reserved":
            r.wasted_ns = max(0, now_ns - (r.activated_ns or r.created_ns))
            self.wasted += r.wasted_ns
        r.state = "released"
        r.released_ns = now_ns
        self.released += 1
        return True

    def expire(self, *, now_ns: int) -> list[ReservationKey]:
        changed = []
        for key, r in self._reservations.items():
            if r.state in ("reserved", "active"):
                before = r.state
                self._expire_one(r, now_ns)
                if r.state == "expired" and before != "expired":
                    changed.append(key)
        return changed

    def invalidate_stale(
        self,
        state: StateSnapshot,
        request: RequestSpec,
        *,
        now_ns: int,
    ) -> int:
        count = 0
        for key, r in self._reservations.items():
            if r.state not in ("reserved", "active"):
                continue
            if not key.matches(state, request):
                r.state = "invalidated"
                r.released_ns = now_ns
                r.wasted_ns = max(0, now_ns - (r.activated_ns or r.created_ns))
                self.wasted += r.wasted_ns
                self.invalidated += 1
                count += 1
        return count

    def snapshot(self) -> dict[str, object]:
        return {
            "reserved": sum(
                r.state == "reserved" for r in self._reservations.values()
            ),
            "active": sum(r.state == "active" for r in self._reservations.values()),
            "released": self.released,
            "expired": self.expired,
            "invalidated": self.invalidated,
            "activated": self.activated,
            "wasted_ns": self.wasted,
            "keys": {
                str(k): {
                    "state": r.state,
                    "created_ns": r.created_ns,
                    "expires_ns": r.expires_ns,
                    "activated_ns": r.activated_ns,
                    "released_ns": r.released_ns,
                    "wasted_ns": r.wasted_ns,
                    "bytes": r.bytes,
                }
                for k, r in self._reservations.items()
            },
        }
