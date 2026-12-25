from risk_search import *
from tip_geometry import Rot


class AngleArm(Arm):
    roll = side = 0

    def plan(self, k, obs, offset=0):
        if not self.flat:
            return super().plan(k, obs, offset)
        a = self.robot
        yaw, angle, cx, z = self.config
        R = Rot.from_euler("z", yaw, degrees=True).as_matrix()
        rot = Rot.from_matrix(
            R @ pitch(angle) @ Rot.from_euler("x", self.roll, degrees=True).as_matrix()
        ).as_quat()[[3, 0, 1, 2]]
        goal = np.array(obs["xyz"]) - R @ np.array(
            [cx, (0.031 if k == "B" else 0.011) + self.lateral, 0]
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
        points = [
            goal + R @ np.array([self.side / 1000, 0, 0.085]),
            goal,
            goal + [0, 0, 0.1],
            goal + [0.1, 0, 0.1],
        ]
        if not getattr(self, "carry_requested", True):
            points.pop()
        for p in points:
            for point in [p] if len(path) == 1 else np.linspace(prev, p, 11)[1:]:
                if len(path) == 1 and getattr(self, "elbow_search", False):
                    from pose_paths import paths
                    from pose_ik import Branches

                    q, self.branch_status = paths(
                        self,
                        point,
                        Rot.from_quat(rot[[1, 2, 3, 0]]).as_matrix(),
                        self.start,
                        Branches(a),
                    )
                elif len(path) == 1:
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
                    prior = q
                    q = a.solve("r", (point, rot), q)
                    if q is None and getattr(self, "elbow_search", False):
                        from pose_paths import paths
                        from pose_ik import Branches

                        alt, self.branch_status = paths(
                            self,
                            point,
                            Rot.from_quat(rot[[1, 2, 3, 0]]).as_matrix(),
                            prior,
                            Branches(a),
                        )
                        if (
                            alt is not None
                            and max(abs(alt[27:34] - prior[27:34])) < 0.2
                        ):
                            q = alt
                if q is None:
                    return "IK_" + str(len(path))
                if a.check(a.path(path[-1], q)):
                    return "collision"
                path.append(q)
            prev = p
        return path


from whole_v2 import T
