from .dual_world import *


def move(w, j, delta, n=700):
    a = w.b.robot
    s = "lr"[j]
    x = w.d.qpos.copy()
    x[:54] = w.cmd.ravel()
    # Exclude grasped free bodies in the kinematics scratch copy only.
    for body in set(w.body):
        if w.drawer and body != w.body[1]:
            continue
        adr = w.m.jnt_qposadr[w.m.body_jntadr[body]]
        x[adr : adr + 3] = 2.0 + int(body == w.body[0])
    a.fk(x)
    p, r = a.pose(s)
    last = x.copy()
    for t in np.linspace(0, 1, n // 35 + 1)[1:]:
        y = a.solve(s, (p + np.array(delta) * t * t * (3 - 2 * t), r), last)
        if y is None:
            raise RuntimeError("ik_" + s + str(a.contacts(a.d)))
        ix = slice(j * 27, j * 27 + 7)
        if max(abs(y[ix] - last[ix])) > 0.24:
            raise RuntimeError("jump")
        for q in np.linspace(last[ix], y[ix], 36)[1:]:
            w.cmd[j, :7] = q
            w.step()
        last = y


def opened(w):
    return round(float(w.d.joint("slide").qpos[0]) * 1000, 2)


def placement(w):
    obj = w.d.body("object")
    return (obj.xpos - np.array([0.638 - opened(w) / 1000, -0.321, -0.225])) * 1000


def insert(w):
    delta = placement(w)
    move(w, 1, [-delta[0] / 1000, -delta[1] / 1000, 0], 980)
    move(w, 1, [0, 0, (46 - placement(w)[2]) / 1000], 490)
    for t in range(2169, 1569, -1):
        w.cmd[1, 7:] = w.path[1, t, 7:]
        w.step()
    move(w, 1, [0, 0, 0.09], 700)
    for _ in range(900):
        w.step()
