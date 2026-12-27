"""Small real-MuJoCo P replay: static scene with repeated perception checks.

This is a measurement fixture, not a new control policy.  It calls the same
World.capture/detect path and advances only the MuJoCo clock while keeping
the scene static, so a full-perception baseline would call detect once per
frame.  The P gate can reuse the cached full observation once stable.
"""

from __future__ import annotations

import time

from .perception_gate import PerceptionGate, PerceptionGateConfig
from .perception_shadow import PerceptionShadow


def static_replay(seed: int = 815, frames: int = 50, step_ms: int = 40,
                  max_cache_ms: float = 200.0, enabled=True, shadow_only=False) -> dict:
    from .table import World, detect, sample

    items, bins, target, action = sample(seed)
    world = World(items, bins, target)
    gate = PerceptionGate(
        PerceptionGateConfig(
            max_cache_ms=max_cache_ms,
            min_stable_frames=3,
        ),
        shadow=shadow_only,
    )
    calls = []

    def detect_counted(frames_in, seed_in, **kw):
        calls.append(seed_in)
        return detect(frames_in, seed_in, **kw)

    shadow = PerceptionShadow(world, gate, detect_fn=detect_counted)
    world.vision="raw"
    if enabled:world.prbf_prepare_observer=shadow.pre_segment
    positions=[]
    t0 = float(world.d.time)
    started = time.monotonic()
    try:
        for k in range(frames):
            world.d.time = t0 + k * step_ms / 1000.0
            obs=shadow.observe(world.d) if enabled else detect_counted(world.capture(world.d),world.seed,x_limit=.255)
            if obs is None:
                raise RuntimeError(f"no detection at frame {k}")
            positions.append(list(obs["xyz"]))
        return {
            "enabled":enabled,"shadow":shadow_only,
            "positions":positions,
            "seed": seed,
            "frames": frames,
            "step_ms": step_ms,
            "max_cache_ms": max_cache_ms,
            "baseline_full_calls": frames,
            "actual_full_calls": len(calls),
            "would_reuse": shadow.counts["would_reuse"],
            "saved_ratio": round(1 - len(calls) / frames, 4) if frames else 0.0,
            "wall_s": round(time.monotonic() - started, 3),
            "counts": dict(shadow.counts),
        }
    finally:
        world.close()
