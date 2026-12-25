"""Marvin shoulder/elbow redundancy scan. All solutions require exact model verification."""

import numpy as np
from scipy.spatial.transform import Rotation as R


def frame(x, y):
    x = x / np.linalg.norm(x)
    z = np.cross(x, y)
    z = z / np.linalg.norm(z)
    return np.stack((x, np.cross(z, x), z), axis=1)


class Branches:
    def __init__(self, a):
        self.a = a
        a.fk(a.home)
        ids = a.ids["r"]
        self.ix = a.m.jnt_qposadr[ids]
        self.lo, self.hi = a.m.jnt_range[ids].T
        d = a.d
        self.s, e, w = d.xanchor[ids[[0, 3, 4]]].copy()
        self.u = e - self.s
        self.v = w - e
        self.home = d.body("r_arm_link7").xmat.copy().reshape(3, 3)
        assert (
            np.max(
                abs(
                    d.xaxis[ids]
                    - np.array(
                        [
                            [0, -1, 0],
                            [0, 0, -1],
                            [0, -1, 0],
                            [0, 0, -1],
                            [0, -1, 0],
                            [0, 0, -1],
                            [-1, 0, 0],
                        ]
                    )
                )
            )
            < 1e-5
        )

    def branches(self, p, n=180):
        t = p - self.s
        u, v = self.u, self.v
        A = u[:2] @ v[:2]
        B = u[0] * v[1] - u[1] * v[0]
        c = ((t @ t - u @ u - v @ v) / 2 - u[2] * v[2]) / np.hypot(A, B)
        if abs(c) > 1:
            return
        for q4 in np.arctan2(B, A) + np.array([-1, 1]) * np.arccos(c):
            if not self.lo[3] <= q4 <= self.hi[3]:
                continue
            E = R.from_euler("z", -q4).as_matrix()
            r = u + E @ v
            basis = frame(t, [0, 0, 1]) @ frame(r, u).T
            S = (
                R.from_rotvec(
                    np.arange(n)[:, None] * 2 * np.pi / n * t / np.linalg.norm(t)
                ).as_matrix()
                @ basis
            )
            j = -R.from_matrix(S).as_euler("YZY")
            for h in [
                j,
                np.column_stack(
                    (
                        (j[:, 0] % (2 * np.pi)) - np.pi,
                        -j[:, 1],
                        (j[:, 2] % (2 * np.pi)) - np.pi,
                    )
                ),
            ]:
                ok = ((h >= self.lo[:3]) & (h <= self.hi[:3])).all(axis=1)
                if ok.any():
                    yield np.column_stack((h[ok], np.full(ok.sum(), q4))), (
                        S[ok] @ E
                    ).transpose(0, 2, 1)

    def candidates(self, p, rot, seed, n=180):
        out = []
        for q, M in self.branches(p, n):
            w = M @ rot @ self.home.T
            wrist = np.column_stack(
                (
                    np.arctan2(w[:, 2, 0], w[:, 0, 0]),
                    -np.arcsin(np.clip(w[:, 1, 0], -1, 1)),
                    np.arctan2(w[:, 1, 2], w[:, 1, 1]),
                )
            )
            valid = ((wrist >= self.lo[4:]) & (wrist <= self.hi[4:])).all(axis=1)
            out.extend(np.column_stack((q, wrist))[valid])
        for h in sorted(out, key=lambda x: np.linalg.norm(x - seed[self.ix])):
            s = seed.copy()
            s[self.ix] = h
            yield s

    def scan(self, p, rots, n=180):
        found = np.zeros(len(rots), bool)
        for q, M in self.branches(p, n):
            w = M[:, None] @ (rots @ self.home.T)
            ok = (w[:, :, 1, 0] >= -np.sin(self.hi[5])) & (
                w[:, :, 1, 0] <= -np.sin(self.lo[5])
            )
            ok &= np.abs(np.arctan2(w[:, :, 1, 2], w[:, :, 1, 1])) <= self.hi[6]
            ok &= np.abs(np.arctan2(w[:, :, 2, 0], w[:, :, 0, 0])) <= self.hi[4]
            found |= ok.any(axis=0)
        return found


if __name__ == "__main__":
    from angle_run import AngleArm, T, pitch
    from itertools import product

    b = AngleArm(5)
    a = b.robot
    ik = Branches(a)
    grid = np.array(list(product(range(0, 360, 15), [0, 15, 25, 40, 60], [-30, 0, 30])))
    rots = np.array(
        [
            R.from_euler("z", y, degrees=True).as_matrix()
            @ pitch(p)
            @ R.from_euler("x", r, degrees=True).as_matrix()
            for y, p, r in grid
        ]
    )
    rows = []
    err = []
    for x, y, z in product(
        np.linspace(-145, 145, 10), np.linspace(-105, 105, 10), [70, 120, 170]
    ):
        p = T + np.array([x - 100, y, z]) / 1000
        mask = ik.scan(p, rots)
        rows.append(mask)
        for j in np.flatnonzero(mask)[::50]:
            q = next(ik.candidates(p, rots[j], a.home))
            a.fk(q)
            pos, quat = a.pose("r")
            err.append(
                [
                    np.linalg.norm(pos - p),
                    R.from_matrix(
                        rots[j].T @ R.from_quat(quat[[1, 2, 3, 0]]).as_matrix()
                    ).magnitude(),
                ]
            )
    print("FK", len(err), np.max(err, axis=0), "reach", np.sum(rows))
    assert np.max(err) < 0.0001
    np.savez_compressed("results/pose_grid.npz", grid=grid, reach=rows)
    print(np.sum(rows, axis=0).reshape(24, -1).sum(axis=1))
