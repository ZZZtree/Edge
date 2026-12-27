from .dual_world import *


def retreat(w, delta, steps=550):
    q = w.cmd.copy()
    a = w.b.robot
    x = w.d.qpos.copy()
    x[:54] = q.ravel()
    x[56:59] = 2.0
    a.fk(x)
    p, r = a.pose("l")
    y = a.solve("l", (p + delta, r), x)
    if y is None:
        raise RuntimeError("withdraw_ik")
    for t in np.linspace(0, 1, steps):
        w.cmd[0, :7] = q[0, :7] + (y[:7] - q[0, :7]) * t * t * (3 - 2 * t)
        w.step()
