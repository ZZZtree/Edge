"""Fallback for horizontal objects. Filter grasp candidates before physics preview."""

from pose_ik import Branches, R, np
from angle_run import attempt, configure, pitch, T


class Setup:
    def __init__(self, *args):
        pass

    def test(self, *args):
        return {}


def candidates(b, o, hand, carry, limit=5):
    ik = Branches(b.robot)
    k = configure(b, o, 2, hand=hand)
    base, p0 = b.config[:2]
    y = o["yaw"]
    sign = 1 if y >= 0 else -1
    count = 0
    options = [
        (20, -45, -15, -30),
        (10, -30, 0, -30),
        (10, -45, 0, -30),
        (20, -45, 15, -30),
        (20, -15, 0, -30),
        (30, -15, 0, -30),
        (20, -30, 0, 30),
        (10, 30, 15, 30),
        (0, 45, 30, -30),
        (30, -30, 0, -30),
        (30, 0, 15, 30),
        (40, 0, 0, -30),
    ]
    if k == "B":
        options = [
            (40, -15, -10, -30),
            (30, -15, -10, -30),
            (30, 15, -10, -30),
            (40, -30, -10, -30),
            (40, -30, -20, -30),
        ] + options
    for offset, roll, dp, side in options:
        yaw = y - sign * offset
        v = [side, sign * roll, dp, yaw - base, 0, 0]
        attempt(b, o, v, carry=carry, hand=k, servo=Setup)
        _, p, x, z = b.config
        m = R.from_euler("z", yaw, degrees=True).as_matrix()
        g = np.asarray(o["xyz"]) - m @ np.array(
            [x, (0.031 if k == "B" else 0.011) + b.lateral, 0]
        )
        g[2] = T[2] + z
        rot = m @ pitch(p) @ R.from_euler("x", v[1], degrees=True).as_matrix()
        pts = [g, g + [0, 0, 0.1], g + m @ [side * 0.001, 0, 0.085]]
        if carry:
            pts.append(g + [0.1, 0, 0.1])
        if all(ik.scan(t, rot[None], 180)[0] for t in pts):
            yield v
            count += 1
            if count >= limit:
                return
