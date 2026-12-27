"""Trajectory data v1. Ground truth only in setup, teacher generation and scoring."""

from pathlib import Path
import json, sys
import numpy as np
from ..scene import Scene, mj
from ..adaptive3d import detect, unit, geometric
from ..runtime3d import Interaction3D

D = 0.0275
BANK = np.arange(-11, 12, dtype=float)


def setup(s, seed, case):
    s.reset(seed, ood=case == "size", stress="combined" if case == "stress" else False)
    rng = np.random.default_rng(seed + 300000)
    tilt = rng.uniform(-0.42, 0.42)
    if case == "tilt":
        tilt = rng.choice([-1, 1]) * rng.uniform(0.53, 0.85)
    s.m.jnt_axis[1] = [0, np.sin(tilt), np.cos(tilt)]
    if s.kind:
        lo, hi = {"tiny": (0.085, 0.105), "size": (0.11, 0.135)}.get(case, (0.14, 0.36))
        s.radius = rng.uniform(lo, hi)
        s.m.jnt_pos[1, 0] = -s.sign * s.radius
    s.rewind()


def observe(s, end, pts):
    items = detect(s.rgb(), fast=True)
    if not items:
        return False
    pos = min((c[0] for c in items), key=lambda p: np.linalg.norm(p - end))
    if not 0.005 < np.linalg.norm(pos - pts[-1]) < 0.06:
        return False
    pts.append(pos)
    return True


def probe(s, model):
    a = model.select(s.rgb(), "pull")
    if a["status"] != "candidate":
        return "unseen"
    p = np.array(a["xyz_m"])
    if not s.latch(p):
        return "miss"
    pts = [p]
    commands = [p + [0, 0.007, 0]]
    direction = np.array([0.0, -1.0, 0.0])
    for j in range(2):
        end = commands[-1] + D * direction
        if s.drive(np.linspace(commands[-1], end, 73)) > 0.033:
            return "tracking"
        if not observe(s, end, pts):
            return "vision"
        commands.append(end)
        direction = unit(geometric(pts) + (pts[-1] + [0, 0.007, 0] - end) * 0.5 / D)
    return pts, commands


def analytic(pts):
    x, y, z = np.subtract(pts[-1], pts[0])
    return -2 * x / max(x * x + y * y + z * z, 1e-5)


def arc(k, axis, n=8):
    angle = (np.arange(n) + 0.5) * k * D
    return np.outer(np.cos(angle), axis) - np.outer(np.sin(angle), [1, 0, 0])


def plane(pts):
    _, y, z = pts[-1] - pts[0]
    return unit(np.array([0.0, y, z]))


def score(s, peak):
    if peak > 0.033:
        return "tracking"
    if s.i != 0:
        return "part"
    return "ok" if s.progress() >= 0.20 else "short"


def save(s):
    flag = mj.mjtState.mjSTATE_INTEGRATION
    v = np.empty(mj.mj_stateSize(s.m, flag))
    mj.mj_getState(s.m, s.d, v, flag)
    return v, s.m.cam_pos.copy(), s.rng.bit_generator.state


def restore(s, state):
    v, c, r = state
    s.rng.bit_generator.state = r
    s.m.cam_pos[:] = c
    mj.mj_setState(s.m, s.d, v, mj.mjtState.mjSTATE_INTEGRATION)
    mj.mj_forward(s.m, s.d)


def replay(s, start, ds):
    peak = 0
    for d in ds:
        end = start + D * d
        peak = max(peak, s.drive(np.linspace(start, end, 73)))
        if peak > 0.033:
            break
        start = end
    return peak


def collect(root, n):
    root.mkdir(parents=True, exist_ok=True)
    model = Interaction3D(fast_rgb=True)
    s = Scene()
    try:
        with (root / "episodes.jsonl").open("x") as f:
            for j in range(n):
                seed = 210000 + j
                case = "stress" if j // 3 % 4 == 0 else "train"
                setup(s, seed, case)
                result = probe(s, model)
                row = dict(seed=seed, case=case, intent="pull", schema=1)
                if isinstance(result, str):
                    row["failure"] = result
                else:
                    pts, cmd = result
                    snap = save(s)
                    costs = []
                    ks = np.unique(
                        np.r_[
                            np.clip(round(analytic(pts)) + np.arange(-3, 4), -11, 11),
                            0,
                            np.random.default_rng(seed).choice(BANK, 2),
                        ]
                    )
                    for k in ks:
                        restore(s, snap)
                        peak = replay(s, cmd[-1], arc(k, plane(pts))[2:])
                        costs.append([float(k), float(peak), score(s, peak)])
                    row.update(
                        obs=np.array(pts).tolist(),
                        cmd=np.array(cmd).tolist(),
                        branches=costs,
                    )
                f.write(json.dumps(row) + "\n")
                if j % 50 == 0:
                    print(j, flush=True)
                    f.flush()
    finally:
        s.r.close()


if __name__ == "__main__":
    collect(Path(sys.argv[1]), int(sys.argv[2]))
