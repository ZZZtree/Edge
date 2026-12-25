from brain_guard import *
from whole_v2 import fingers
from scipy.spatial.transform import Rotation as Rot


def pitch(y):
    return Rot.from_euler("y", y, degrees=True).as_matrix() @ np.diag([1.0, -1.0, -1.0])


def tips(b, f):
    a = b.robot
    q = b.start.copy()
    q[34:54] = f
    a.fk(q)
    d = a.d
    w = d.body("r_arm_link7")
    R = w.xmat.reshape(3, 3).T
    pts = []
    for j in (119, 131):
        mesh = b.m.mesh(b.m.geom_dataid[j])
        v = b.m.mesh_vert[mesh.vertadr[0] : mesh.vertadr[0] + mesh.vertnum[0]] @ (
            R @ d.geom_xmat[j].reshape(3, 3)
        ).T + R @ (d.geom_xpos[j] - w.xpos)
        pts.append(v * 1000)
    return pts


def grasp(t, i):
    f = fingers("B")
    f[1:4] = np.deg2rad(t)
    f[5:8] = np.deg2rad(i)
    return f


if __name__ == "__main__":
    b = Extended(1)
    b.reset(dict(pose=pose(1, 9)))
    for t, i in [(20, 37), (22, 38), (24, 40), (26, 42), (27, 44)]:
        v = tips(b, grasp(t, i))
        for a in [10, 20, 30]:
            z = [p @ pitch(a).T for p in v]
            print(t, i, a, [(np.round(p.min(0)), np.round(p.max(0))) for p in z])
    b.close()
