"""Experimental MuJoCo-only reorientation using measured object-to-wrist transform."""

import copy
import numpy as np
from scipy.spatial.transform import Rotation as R
from whole_v2 import T, sizes
from brain_trial import score


def trial(b, sign, spin=0, dx=0, record=None, dy=0.015, feedback=None):
    d = copy.copy(b.d)
    a = b.robot
    w = d.body("r_arm_link7")
    start = d.xpos[b.obj].copy()
    axis = d.xmat[b.obj].reshape(3, 3)[:, 0].copy()
    target = np.array([0, 0, sign])
    rv = R.align_vectors(target[None], axis[None])[0].as_rotvec()
    # Move the wrist about the object's center in SE(3).
    rel = w.xpos - start
    rot = w.xmat.copy().reshape(3, 3)
    q = b.start.copy()
    q[27:54] = d.qpos[27:54]
    q[34:54] = b.end
    pos = start.copy()
    pos[0] += dx
    pos[1] += dy
    high = pos.copy()
    high[2] = T[2] + 0.15
    low = pos.copy()
    low[2] = T[2] + sizes[b.i][1] / 2000 + 0.003

    def pose(t):
        return (
            R.from_euler("z", spin * t, degrees=True).as_matrix()
            @ R.from_rotvec(rv * t).as_matrix()
        )

    seq = []
    for phase, N, origin, goal in [
        ("rotate", 36, start, high),
        ("lower", 21, high, low),
    ]:
        for j in range(1, N + 1):
            t = j / N
            r = pose(t if phase == "rotate" else 1)
            xyz = (1 - t) * origin + t * goal + r @ rel
            quat = R.from_matrix(r @ rot).as_quat()[[3, 0, 1, 2]]
            nxt = a.solve("r", (xyz, quat), q)
            if nxt is None:
                return phase + "_ik" + str(j) + str(a.contacts(a.d))
            if max(abs(nxt[27:34] - q[27:34])) > 0.18 or a.check(a.path(q, nxt)):
                return phase + "_path"
            seq.append((phase, q, nxt))
            q = nxt
    opened = q.copy()
    opened[34:54] = b.pre
    seq.append(("release", q, opened))
    back = opened.copy()
    for j in range(1, 16):
        nxt = a.solve("r", (xyz + [0, 0, 0.006 * j], quat), back)
        if nxt is None or a.check(a.path(back, nxt)):
            return "retreat_ik"
        seq.append(("retreat", back, nxt))
        back = nxt
    seq.append(("settle", back, back))
    lost = 0
    stable = []
    for phase, q, nxt in seq:
        N = {"rotate": 38, "lower": 36, "release": 400, "retreat": 35, "settle": 1200}[
            phase
        ]
        for j in range(1, N + 1):
            v = q + (nxt - q) * (j / N)
            b.step(d, v, v[34:54])
            if d.warning.number.any():
                return "unstable"
            if j % 5 == 0:
                if phase == "settle" and j > 700:
                    stable.append(
                        (
                            d.xpos[b.obj].copy(),
                            abs(d.xmat[b.obj, 6]),
                            np.linalg.norm(d.qvel[-6:-3]),
                            np.linalg.norm(d.qvel[-3:]),
                        )
                    )
                grip, bad, _ = score(b, d, b.origin)
                if bad:
                    return phase + "_collision"
                if phase in ("rotate", "lower"):
                    lost = 0 if grip else lost + 1
                    if lost >= 6:
                        return phase + "_lost"
            if record and j % 33 == 0:
                record(phase, d)
    z = abs(d.xmat[b.obj].reshape(3, 3)[2, 0])
    if feedback is not None:
        feedback.update(
            axis=float(z), delta=(d.xpos[b.obj, :2] - b.origin[:2]).tolist()
        )
    if z < 0.996 or np.linalg.norm(d.xpos[b.obj, :2] - b.origin[:2]) > 0.015:
        return "tilted" + str(
            (round(float(z), 3), np.round((d.xpos[b.obj] - low) * 1000, 1).tolist())
        )
    if any("object" in x and "table" not in x for x in a.contacts(d)):
        return "still_held"
    if not any("object" in x and "table" in x for x in a.contacts(d)):
        return "unsupported"
    drift = np.linalg.norm(np.ptp([s[0] for s in stable], axis=0))
    if (
        drift > 0.002
        or min(s[1] for s in stable) < 0.996
        or np.mean([s[2] for s in stable]) > 0.01
        or np.mean([s[3] for s in stable]) > 0.2
    ):
        return "unstable"
    if record:
        record("settle", d)
    return "upright"


def test(idx):
    from BrainDesk import Desk, DEFAULT
    from angle_rsi import attempt, detect

    layout = [p[:] for p in DEFAULT]
    layout[0], layout[idx] = layout[idx], layout[0]
    layout[idx][2] = 0
    for j, p in enumerate(layout):
        if j != idx:
            p[:2] = [[145, 103], [-145, -105], [145, -100], [-145, 105]][j]
    b = Desk(layout, idx)
    try:
        o = detect(b.capture(b.d), b.seed, 0.255, True)
        b.carry_requested = False
        res = attempt(b, o, [0] * 6, True, carry=False)
        print(idx, res["reason"], res["audit_ok"], flush=True)
        if not res["audit_ok"]:
            return
        for sign in [-1]:
            for dx in [0.015, 0.02, 0.025]:
                print(
                    idx,
                    sign,
                    dx,
                    [(s, trial(b, sign, s, dx)) for s in [6, 8, 10, 12, 14]],
                    flush=True,
                )
    finally:
        b.close()


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(3) as p:
        list(p.map(test, range(3)))
