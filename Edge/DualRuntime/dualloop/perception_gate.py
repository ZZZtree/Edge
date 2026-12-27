"""P: decide when a full perception pass is still required.

This module is deliberately independent of OpenCV, MuJoCo, models and robot
geometry.  A caller supplies cheap per-frame evidence; the gate only decides
whether a full detection/recompute is required.  The baseline full pass is
never changed when the module is not used.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class PerceptionObservation:
    """Cheap evidence available before a full segmentation/detection pass."""

    frame_id: str
    seq: int
    sim_time_ns: int
    pose_rev: int
    brightness: float
    depth_valid_ratio: float = 1.0
    depth_residual_m: float = 0.0
    position: tuple[float, ...] | None = None
    occluded: bool = False
    missing: bool = False


@dataclass(frozen=True)
class PerceptionGateConfig:
    max_cache_ms: float = 100.0
    min_stable_frames: int = 3
    max_brightness_delta: float = 5.0
    min_depth_valid_ratio: float = 0.55
    max_depth_residual_m: float = 0.004
    min_visible_displacement_m: float = 0.004
    mandatory_phases: tuple[str, ...] = (
        "descend",
        "close",
        "trial",
        "transport", "lower", "retreat", "settle", "release",
        "verify",
        "lift",
        "carry",
        "hold",
    )


@dataclass(frozen=True)
class PerceptionDecision:
    action: str
    reason: str
    would_reuse: bool = False
    cache_age_ms: float | None = None
    stable_frames: int = 0


def _distance(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    if len(a) != len(b):
        return math.inf
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


class PerceptionGate:
    """Cross-frame cache gate with shadow and mandatory-fresh semantics.

    The anchor is the last full detection.  Every cheap frame is compared
    against both the immediately preceding frame (sudden change) and the
    anchor/trusted observation (slow cumulative drift).  A successful reuse
    never moves the anchor and therefore never refreshes observation time or
    target identity.
    """

    def __init__(
        self,
        config: PerceptionGateConfig | None = None,
        *,
        shadow: bool = False,
    ):
        self.config = config or PerceptionGateConfig()
        self.shadow = shadow
        self.reset()

    def reset(self) -> None:
        self._anchor: PerceptionObservation | None = None
        self._trusted: PerceptionObservation | None = None
        self._previous: PerceptionObservation | None = None
        self._stable = 0
        self._last_decision: PerceptionDecision | None = None

    @property
    def anchor(self) -> PerceptionObservation | None:
        return self._anchor

    @property
    def last_decision(self) -> PerceptionDecision | None:
        return self._last_decision

    def requires_fresh(self, phase: str) -> bool:
        return phase in self.config.mandatory_phases

    def _compare(self, obs: PerceptionObservation, anchor: PerceptionObservation) -> str | None:
        """Return a recompute reason, or None for a stable candidate."""
        c = self.config
        if obs.sim_time_ns <= anchor.sim_time_ns:
            return "time_non_monotonic"
        if obs.pose_rev != anchor.pose_rev:
            return "camera_pose_changed"
        if (obs.sim_time_ns - anchor.sim_time_ns) / 1e6 > c.max_cache_ms:
            return "cache_age_limit"
        if obs.depth_valid_ratio < c.min_depth_valid_ratio:
            return "depth_invalid"
        if obs.depth_residual_m > c.max_depth_residual_m:
            return "depth_residual"
        if abs(obs.brightness - anchor.brightness) > c.max_brightness_delta:
            return "brightness_changed"
        if obs.position is not None and anchor.position is not None:
            if _distance(obs.position, anchor.position) > c.min_visible_displacement_m:
                return "position_changed_vs_anchor"
        elif (obs.position is None) != (anchor.position is None):
            return "position_unknown"
        return None

    def _candidate(self, obs: PerceptionObservation, required_fresh: bool) -> tuple[bool, str, float | None]:
        c = self.config
        if required_fresh:
            return False, "mandatory_fresh", None
        if obs.missing:
            return False, "missing_frame", None
        if obs.occluded:
            return False, "occluded", None
        if self._anchor is None:
            return False, "cold", None
        if self._previous is not None and obs.sim_time_ns <= self._previous.sim_time_ns:
            return False, "time_non_monotonic", None
        if self._previous is not None and obs.seq <= self._previous.seq:
            return False, "stale_sequence", None
        age_ms = (obs.sim_time_ns - self._anchor.sim_time_ns) / 1e6
        if age_ms < 0:
            return False, "time_non_monotonic", age_ms
        reason = self._compare(obs, self._anchor)
        if reason:
            return False, reason, age_ms
        if self._trusted is not None:
            reason = self._compare(obs, self._trusted)
            if reason:
                return False, "trusted_" + reason, age_ms
        if self._previous is not None:
            if abs(obs.brightness - self._previous.brightness) > c.max_brightness_delta:
                return False, "brightness_changed_vs_previous", age_ms
            if obs.position is not None and self._previous.position is not None:
                if _distance(obs.position, self._previous.position) > c.min_visible_displacement_m:
                    return False, "position_changed_vs_previous", age_ms
        return True, "stable", age_ms

    def evaluate(
        self,
        obs: PerceptionObservation,
        *,
        identical: bool = False,
        required_fresh: bool = False,
        phase: str | None = None,
    ) -> PerceptionDecision:
        """Return recompute/reuse for one frame.

        ``required_fresh=True`` or a phase in ``mandatory_phases`` forces a
        full pass even if the cheap signals look stable.  In shadow mode the
        returned action is always ``recompute``; ``would_reuse`` records what
        the gate would have decided without actually skipping anything.
        """

        if phase is not None and self.requires_fresh(phase):
            required_fresh = True
        ok, reason, age_ms = self._candidate(obs, required_fresh)
        if ok:
            self._stable += 1
        elif not (identical and reason=="cache_age_limit"):
            self._stable = 0
        would_reuse = ok and self._stable >= self.config.min_stable_frames
        action = "reuse" if would_reuse and not self.shadow else "recompute"
        if self.shadow and would_reuse:
            reason = "shadow:" + reason
        decision = PerceptionDecision(
            action=action,
            reason=reason,
            would_reuse=would_reuse,
            cache_age_ms=age_ms,
            stable_frames=self._stable,
        )
        self._previous = obs
        self._last_decision = decision
        return decision

    def record_full(self, obs: PerceptionObservation, *, trusted: bool = True) -> None:
        """Record that a real full detection completed for this frame.

        The stability counter is intentionally not reset here: a full pass
        during the initial three-frame warmup is still a stable frame.  A
        strong change / mandatory refresh has already reset the counter in
        ``evaluate``, so only normal calibration passes preserve it.
        """

        self._anchor = obs
        if trusted:
            self._trusted = obs
        self._previous = obs

    def set_trusted(self, obs: PerceptionObservation) -> None:
        """Update historical trusted state without changing the full anchor."""

        self._trusted = obs
