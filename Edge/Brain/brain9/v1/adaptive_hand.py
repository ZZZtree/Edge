from tip_geometry import *
from whole_v2 import fingers


class Arm(Extended):
    def plan(self, k, obs, offset=0):
        if not self.flat:
            return super().plan(k, obs, offset)
        a = self.robot
        yaw, angle, cx, z = self.config
        R = Rot.from_euler("z", yaw, degrees=True).as_matrix()
        rot = Rot.from_matrix(R @ pitch(angle)).as_quat()[[3, 0, 1, 2]]
        goal = np.array(obs["xyz"]) - R @ np.array(
            [cx, 0.031 if k == "B" else 0.011, 0]
        )
        goal[2] = T[2] + z
        q = self.start.copy()
        q[27:34] = [-0.1, -0.1, -0.15, -1.75, -1.6, 0.2, -0.35]
        seeds = [q.copy()]
        for angles in [
            [-0.3, -0.05, 0.1, -1.75, 0, 0.25, 0.15],
            [0.4, -0.8, 0.6, -1.4, -2.0, -0.2, 0.2],
            [-0.7, 0.3, -1.1, -1.6, -0.5, -0.6, -0.45],
        ]:
            alt = q.copy()
            alt[27:34] = angles
            seeds.append(alt)
        path = [self.start]
        for p in [goal + [0, 0, 0.085], goal, goal + [0, 0, 0.1], goal + [0.1, 0, 0.1]]:
            for point in [p] if len(path) == 1 else np.linspace(prev, p, 11)[1:]:
                if len(path) == 1:
                    q = next(
                        (
                            v
                            for start in seeds
                            if (v := a.solve("r", (point, rot), start)) is not None
                            and not a.check(a.path(path[-1], v))
                        ),
                        None,
                    )
                else:
                    q = a.solve("r", (point, rot), q)
                if q is None:
                    return "IK_" + str(len(path))
                if a.check(a.path(path[-1], q)):
                    return "collision"
                path.append(q)
            prev = p
        return path


class Trial(Guarded):
    def plan(self, r, start):
        q = super().plan(r, start)
        if self.b.flat:
            a = self.b.pre
            z = self.b.end
            g = a if r.skill in ["approach", "descend"] else z
            u = np.linspace(0, 1, len(q))
            s = (u * u * (3 - 2 * u))[:, None]
            q[:, 34:54] = start[34:54] + s * (g - start[34:54])
        return q

    def step(self, d, q):
        super().step(d, q)
        if self.stage == "lift" and self.counts["lift"] == 200:
            obs = self.b.observe(d)
            if not obs or (obs["xyz"][2] - self.obs["xyz"][2]) < 0.008:
                self.invalidate()
                raise Reject("probe_failed")

    def tracking_error(self):
        if self.stage == "descend" and self.b.flat:
            w = self.d.body("r_arm_link7")
            pads = tips(self.b, self.d.qpos[34:54])
            height = min(
                (v @ w.xmat.reshape(3, 3).T)[:, 2].min() for v in pads
            ) + 1000 * (w.xpos[2] - T[2])
            self.clearance = float(height)
            if height < 0.5 or height > self.obs["size_mm"][2] * 0.8:
                raise Reject("pad_clearance")

        if getattr(self.b, "debug", False):
            print(
                self.stage,
                sorted(self.a.contacts(self.d)),
                np.round(self.audit[-1][2], 2),
                np.round(np.rad2deg(self.d.qpos[34:42])),
            )
        return super().tracking_error()


def configure(b, o, attempt, hand=None):
    b.flat = o["flat"]
    w = o["width"]
    if hand not in (None, "A", "B"):
        raise ValueError("invalid hand skill")
    k = hand if hand is not None else ("B" if w + 2 < 30 else "A")
    if b.flat:
        yaw = o["yaw"]
        if abs(yaw) < 7:
            yaw = 0.0
        if attempt == 2:
            yaw = float(np.clip(yaw, -8, 19))
        if attempt == 1:
            yaw = yaw - 180 if yaw > 0 else yaw + 180
        if k == "B":
            b.pre = grasp(22, 38) if w < 20 else grasp(20, 36)
            b.end = grasp(27, 44)
            angle = 20
            cx = 0.104
        else:
            b.pre = grasp(16, 29) if w < 50 else grasp(12, 24)
            b.pre[9:] = np.tile([b.pre[5], b.pre[5], b.pre[5], 0], 3)[:11]
            b.end = fingers("A")
            angle = 25
            cx = 0.092
        pads = tips(b, b.pre)
        floor = -min((p @ pitch(angle).T)[:, 2].min() for p in pads)
        z = (floor + 4.0 + (0.20 * max(w - 22, 0)) + (1 if attempt == 2 else 0)) / 1000
        b.config = (yaw, angle, cx, z)
    return k


def run_case(b, pos, seed, attempt=0, cls=Trial):
    b.reset(dict(pose=pos))
    b.seed = seed
    o = detect(b.capture(b.d), b.seed, 0.255, True)
    if not o:
        return dict(reason="no_vision", accept=False, audit_ok=False)
    k = configure(b, o, attempt)
    p = cls(b, o, "PD" + k + "LXH")
    r = p.test()
    r.update(
        clearance=getattr(p, "clearance", None),
        config=b.config if b.flat else [],
        sensor=o,
        forbidden=sum(v[1] for v in p.audit),
        closed=sum(v[0] for v in p.audit[-42:]),
    )
    return r


if __name__ == "__main__":
    for i in [1, 21, 3, 20, 16]:
        b = Arm(i)
        for yaw in [-1, 30, 60, 90, -45]:
            r = run_case(b, [9, False, yaw, -9, 10], 900 + i)
            print(
                i,
                yaw,
                np.round(r["config"][:4], 4),
                r["reason"],
                r["audit_ok"],
                r["forbidden"],
                np.round(r["delta"]),
                flush=True,
            )
        b.close()
