"""Offline IK for the two-palm contact benchmark. Only simulation coordinates."""

import numpy as np
import mujoco as mj
from scipy.optimize import least_squares
from pathlib import Path

root = Path(__file__).resolve().parent
m = mj.MjModel.from_xml_path(
    str(root / "model/Mujoco/fixture_marvin_5dof_021pro_sim.xml")
)
d = mj.MjData(m)


def solve(side, goal, q):
    s = 1 if side == "l" else -1
    bid = m.body(side + "_arm_link7").id
    idx = [m.joint(side + "_arm_joint" + str(j + 1)).id for j in range(7)]
    R = np.array([[1.0, 0, 0], [0, 0, -s], [0, s, 0.0]])

    def error(v):
        d.qpos[idx] = v
        mj.mj_kinematics(m, d)
        return np.r_[
            d.xpos[bid] - np.array(goal) * [1, s, 1],
            0.19 * (d.xmat[bid] - R.ravel()),
            0.001 * (v - q),
        ]

    lo, hi = m.jnt_range[idx].T
    sol = least_squares(error, q, bounds=(lo + 0.02, hi - 0.02), max_nfev=40)
    if np.linalg.norm(sol.fun[:12]) > 0.001:
        raise ValueError((goal, sol.x, sol.fun))
    return sol.x


if __name__ == "__main__":
    paths = []
    for si, s in [("l", 1), ("r", -1)]:
        q = np.array([0.97 * s, -1.43, -1.09 * s, -1.4, 1.337 * s, 0.42, 0.33 * s])
        path = []
        for y, z in [(y, -0.155) for y in np.linspace(0.193, 0.093, 21)] + [
            (0.093, z) for z in np.linspace(-0.15, -0.045, 22)
        ]:
            q = solve(si, [0.485, y, z], q)
            if len(path) in (0, 20, 42):
                print(
                    si, y, z, q.round(3), d.xpos[m.body(si + "_arm_link4").id].round(3)
                )
            path.append(q)
        paths.append(path)
    a = np.hstack(paths)
    print("max delta", np.abs(np.diff(a, axis=0)).max())
    np.savetxt(root / "grasp.csv", a, delimiter=",", fmt="%.9f")
