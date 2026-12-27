"""P adapter between the existing table perception calls and the gate.

Shadow mode records would-reuse without changing what is returned.  With
shadow disabled, a gate reuse returns the last full observation and, on the
raw path, the last prepared masks; mandatory fresh phases still force a full
capture/detect.  The full pass is never removed from the baseline path.
"""

from __future__ import annotations

import copy
from typing import Callable

from .perception_gate import PerceptionGate, PerceptionObservation


class _FrameEvidence:
    """Cheap downsampled frame statistics; never runs a model."""

    def __init__(self) -> None:
        self._previous_depth: list[object] | None = None

    def observe(
        self,
        frames,
        *,
        seq: int,
        sim_time_ns: int,
        pose_rev: int = 0,
    ) -> PerceptionObservation:
        import numpy as np

        brightness: list[float] = []
        depth_valid: list[float] = []
        depth_residual: list[float] = []
        signatures: list[object] = []
        for j, frame in enumerate(frames):
            rgb = np.asarray(frame[0])[::8, ::8]
            depth = np.asarray(frame[1], dtype=np.float32)[::8, ::8]
            brightness.append(float(rgb.mean()) if rgb.size else 0.0)
            finite = np.isfinite(depth)
            depth_valid.append(
                float(np.count_nonzero(finite & (depth > 0.10) & (depth < 1.8)))
                / max(1, depth.size)
            )
            signature = depth.copy()
            signatures.append(signature)
            if (
                self._previous_depth is not None
                and j < len(self._previous_depth)
                and np.shape(self._previous_depth[j]) == signature.shape
            ):
                prev = np.asarray(self._previous_depth[j], dtype=np.float32)
                finite_delta = (
                    np.isfinite(prev)
                    & np.isfinite(signature)
                    & (prev > 0.10)
                    & (prev < 1.8)
                )
                if np.any(finite_delta):
                    depth_residual.append(
                        float(
                            np.median(
                                np.abs(signature[finite_delta] - prev[finite_delta])
                            )
                        )
                    )
        self._previous_depth = signatures
        return PerceptionObservation(
            frame_id=str(seq),
            seq=seq,
            sim_time_ns=sim_time_ns,
            pose_rev=pose_rev,
            brightness=sum(brightness) / max(1, len(brightness)),
            depth_valid_ratio=sum(depth_valid) / max(1, len(depth_valid)),
            depth_residual_m=sum(depth_residual) / max(1, len(depth_residual)),
            position=None,
        )


class PerceptionShadow:
    """Run P's gate around the existing World.observe path."""

    def __init__(
        self,
        world,
        gate: PerceptionGate,
        *,
        detect_fn: Callable,
        telemetry=None,
        control=None,
    ):
        self.world = world
        self.gate = gate
        self.detect_fn = detect_fn
        self.telemetry = telemetry
        self.control = control
        self.frames = _FrameEvidence()
        self.gate.reset()
        self.seq = 0
        self.counts = {"frames": 0, "would_reuse": 0, "full": 0}
        self._pending = None
        self._cached_views=None
        self._last_obs = None
        self._last_prepared = None

    def reset_branch(self):
        self.gate.reset()
        self.frames = _FrameEvidence()
        self._cached_views = self._last_obs = self._last_prepared = self._pending = None

    def _decide(self, evidence, frames):
        # A gate suggestion alone cannot certify target identity. In live
        # mode only reuse bit-identical RGB-D observations and extrinsics.
        from dataclasses import replace
        import numpy as np
        phase = self._phase()
        # Background and out-of-workspace pixels are not measures of the
        # target depth. Require good depth within every contributing mask.
        masks=getattr(self._last_prepared,"masks",())
        if len(masks)==len(frames) and masks:
            ratios=[]
            for frame,m in zip(frames,masks):
                z=frame[1][m!=0]
                if z.size:
                    ratios.append(float(np.mean((z>.10)&(z<1.8))))
            evidence=replace(evidence,depth_valid_ratio=min(ratios,default=0.0))
        base=self._last_prepared
        identical=bool(self._last_obs is not None and base is not None and len(frames)
                       and len(base)==len(frames)
                       and all(len(a)==len(b) and all(np.array_equal(u,v) for u,v in zip(a,b))
                               for a,b in zip(base,frames)))
        if base is not None and not identical:
            self.gate.reset()
        decision=self.gate.evaluate(evidence,phase=phase,identical=identical)
        if decision.would_reuse and not identical:
            decision=replace(decision,action="recompute",would_reuse=False,reason="observation_changed")
        return decision

    def _phase(self):
        if self.control is None:
            return None
        return getattr(getattr(self.control, "e", None).state, "phase", None)

    def _evidence(self, frames, sim_time_ns: int | None = None) -> PerceptionObservation:
        seq = self.seq
        self.seq += 1
        if sim_time_ns is None:
            prepared = getattr(self.world, "_prbf_prepare_time", None)
            sim_time_ns = int(
                (self.world.d.time if prepared is None else prepared) * 1e9
            )
        if self.gate.requires_fresh(self._phase()):
            # No cache is allowed here. Skip optional image statistics.
            return PerceptionObservation(str(seq),seq,sim_time_ns,0,float("nan"),missing=True)
        return self.frames.observe(
            frames,
            seq=seq,
            sim_time_ns=sim_time_ns,
            pose_rev=0,
        )

    def _record(self, decision, *, frame_id: str, stage: str) -> None:
        self.counts["frames"] += 1
        if decision.would_reuse:
            self.counts["would_reuse"] += 1
        self.counts["full"] += int(decision.action != "reuse")
        if self.telemetry is not None:
            self.telemetry.emit(
                "perception_shadow",
                frame_id=frame_id,
                stage=stage,
                action=decision.action,
                would_reuse=decision.would_reuse,
                reason=decision.reason,
                cache_age_ms=decision.cache_age_ms,
                stable_frames=decision.stable_frames,
                counts=dict(self.counts),
            )

    def pre_segment(self, frames):
        """Called before raw_pose.prepare's segmentation.

        Returns cached prepared views only when real reuse is enabled and
        the gate has enough stable evidence; otherwise returns None so
        raw_pose performs the unchanged full path.
        """
        evidence = self._evidence(frames)
        decision = self._decide(evidence,frames)
        self._pending = (evidence, decision)
        self._record(decision, frame_id=evidence.frame_id, stage="pre_segment")
        if (
            not self.gate.shadow
            and decision.action == "reuse"
            and self._last_prepared is not None
        ):
            return self._cached_views
        return None

    def _consume(self, frames, sim_time_ns: int | None = None):
        pending = self._pending
        self._pending = None
        if pending is not None:
            return pending
        evidence = self._evidence(frames, sim_time_ns)
        decision = self._decide(evidence,frames)
        self._record(decision, frame_id=evidence.frame_id, stage="post_segment")
        return evidence, decision

    def record_initial(self, frames, obs=None) -> None:
        """Record the initial full detection that table.run_one already ran."""

        evidence, _ = self._consume(frames)
        if obs is not None:
            self._cached_views = None if self.gate.requires_fresh(self._phase()) else copy.deepcopy(frames)
            self._last_obs = copy.deepcopy(obs)
            self._last_prepared = self._cached_views
        else:
            self.gate.reset()
            self._last_obs = self._last_prepared = self._cached_views = None
        self.gate.record_full(evidence)

    def observe(self, data):
        """Shadow/full-detect World.observe, with optional cached reuse."""

        has_anchor = getattr(self.world, "anchor", None) is not None
        frames = self.world.capture(data)
        evidence, decision = self._consume(frames, int(data.time * 1e9))
        if (
            not self.gate.shadow
            and decision.action == "reuse"
            and self._last_obs is not None
        ):
            # Do not refresh world.track or the gate's original observation
            # time: this is a cache hit, not a new measurement.
            return copy.deepcopy(self._last_obs)
        # Match Extended.observe used by the table World: x_limit=.255.
        from time import monotonic_ns
        start = monotonic_ns()
        obs = self.detect_fn(frames, self.world.seed, x_limit=0.255)
        if self.telemetry is not None:
            self.telemetry.emit("full_detect", elapsed_ns=monotonic_ns()-start, valid=obs is not None)
        if has_anchor:
            self.world.track = (data.time, obs["xyz"] if obs else None)
        self.gate.record_full(evidence)
        if obs is not None:
            self._cached_views = None if self.gate.requires_fresh(self._phase()) else copy.deepcopy(frames)
            self._last_obs = copy.deepcopy(obs)
            self._last_prepared = self._cached_views
        else:
            self.gate.reset()
            self._last_obs = self._last_prepared = self._cached_views = None
        return obs
