"""Offline only. Test joint ranges on copied bounds, never send relaxed poses to execution."""

from BrainDesk import Desk, DEFAULT
from pose_ik import Branches, R, np
from angle_rsi import attempt
from collections import Counter
import json


class End(Exception):
    pass


out = []
for idx in range(4):
    layout = [p[:] for p in DEFAULT]
    layout[0], layout[idx] = layout[idx], layout[0]
    b = Desk(layout, idx)
    a = b.robot
    ik = Branches(a)
    lo, hi = ik.lo.copy(), ik.hi.copy()

    def capture(side, target, seed):
        p, r = target
        m = R.from_quat(r[[1, 2, 3, 0]]).as_matrix()
        masks = []
        for joints in ([], [5], [6], [5, 6], [4, 5, 6]):
            ik.lo, ik.hi = lo.copy(), hi.copy()
            for j in joints:
                ik.lo[j], ik.hi[j] = (
                    (-np.pi / 2, np.pi / 2) if j == 5 else (-np.pi, np.pi)
                )
            masks.append(bool(ik.scan(p, m[None], 1440)[0]))
        out.append([idx, yaw, name, masks])
        raise End

    a.solve = capture
    for _, yaw, o, old in map(json.loads, open(f"results/orin_pose/pose{idx}.jsonl")):
        y = o["yaw"]
        base = np.clip(y if abs(y) >= 7 else 0, -8, 19)
        for name, dy in [
            ("aligned", y - base),
            ("reverse", y - base - 180 * np.sign(y)),
        ]:
            try:
                attempt(b, o, [0, 0, 0, dy, 0, 0])
            except End:
                pass
    b.close()
for k in ["aligned", "reverse"]:
    print(k, Counter(tuple(x[3]) for x in out if x[2] == k))
json.dump(out, open("results/orin_pose/limits.json", "w"))
