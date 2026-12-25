"""Tabletop lift in a calibrated third-person view. All lengths in SI unless marked."""

from marvin import Robot, Cycle, mj, np
import time

CASES = [
    (
        "居中 · 摩擦 1.00",
        0,
        1.0,
        "双手把红块抬高 5 厘米，停留 1.5 秒后放回。",
        50,
        1500,
    ),
    (
        "偏左 22 mm · 摩擦下降",
        22,
        0.65,
        "用两只手托起红色方块七厘米，保持两秒再放下。",
        70,
        2000,
    ),
    (
        "偏右 26 mm · 摩擦下降",
        -26,
        0.45,
        "把红块举高 0.085 米，等 2500 毫秒再放回原处。",
        85,
        2500,
    ),
]
NAMES = {"r": "A  原 Harness", "i": "B  资源池 v1", "o": "C  优化资源池"}


def red_mask(image):
    a, b, c = image.astype(np.int16).transpose(2, 0, 1)
    return (a > 110) & (a > 2.7 * b) & (b > 1.4 * c) & (c < 60)


def marker(image):
    mask = red_mask(image)
    x = np.flatnonzero(mask.sum(axis=0) > 20)
    y = np.flatnonzero(mask.sum(axis=1) > 20)
    if len(x) < 65 or len(y) < 70:
        return None
    # Calibrated approximate vertical displacement with perspective correction.
    return float(y.mean() - 0.52 * x[-1])


def locate(image):
    # Calibration of the fixed 800x540 overview, constant table height and depth.
    if image.shape != (540, 800, 3):
        raise ValueError("全景相机尺寸错误")
    mask = red_mask(image)
    x = np.flatnonzero(mask.sum(axis=0) > 20)
    if not 108 <= len(x) <= 130 or x[-1] - x[0] > 130 or not 9000 < mask.sum() < 13000:
        raise ValueError("未能从全景图定位单个红块")
    shift = (float(x[0] + x[-1]) / 2 - 472.0) / 400.0
    if abs(shift) > 0.038:
        raise ValueError("红块超出标定区域")
    return shift


def solve_path(r, shift, h, *, reach=0.04):
    # Track the nominal palm rotations while moving the wrist centers in y and z.
    m = r.m
    d = mj.MjData(m)
    path = r.nominal.copy()
    jp = np.empty((3, m.nv))
    jr = jp.copy()
    for k, q in enumerate(path):
        alpha = min(k / 9, 1.0)
        delta = np.array(
            [reach * alpha, shift * alpha, (h + 0.015 - 0.110) * max(0, (k - 20) / 22)]
        )
        if np.linalg.norm(delta) < 1e-8:
            continue
        d.qpos[r.qidx[r.arms]] = q
        mj.mj_kinematics(m, d)
        for i, s in enumerate("lr"):
            j = r.arms[7 * i : 7 * i + 7]
            pos = r.qidx[j]
            body = m.body(s + "_arm_link7").id
            target = d.xpos[body].copy() + delta
            ref = d.xquat[body].copy()
            err = np.zeros(6)
            for _ in range(9):
                mj.mj_kinematics(m, d)
                mj.mj_comPos(m, d)
                err[:3] = target - d.xpos[body]
                mj.mju_subQuat(err[3:], ref, d.xquat[body])
                err[3:] = d.xmat[body].reshape(3, 3) @ err[3:]
                if np.linalg.norm(err) < 1e-5:
                    break
                mj.mj_jacBody(m, d, jp, jr, body)
                J = np.vstack([jp, jr])[:, m.jnt_dofadr[r.jids[j]]]
                d.qpos[pos] += J.T @ np.linalg.solve(J @ J.T + 0.00001 * np.eye(6), err)
            if np.linalg.norm(err) > 0.0001:
                raise ValueError("IK 未收敛")
            q[7 * i : 7 * i + 7] = d.qpos[pos]
    for j, i in enumerate(r.arms):
        lo, hi = r.bounds(m.joint(r.jids[i]).name)
        if not lo <= path[:, j].min() <= path[:, j].max() <= hi:
            raise ValueError("IK 目标超限")
    return path


class TableRobot(Robot):
    def __init__(self):
        self.scene_id = 0
        super().__init__()
        self.nominal = self.path.copy()
        self.original_mu = self.m.geom_friction[:, 0].copy()
        self.reset()

    def reset(self):
        super().reset()
        self.mu(1.0)
        self.d.joint("payload_free").qpos[1] = CASES[self.scene_id][1] / 1000.0
        mj.mj_forward(self.m, self.d)

    def mu(self, v):
        if hasattr(self, "original_mu"):
            self.m.geom_friction[:, 0] = np.minimum(self.original_mu, v)
        self.m.geom("block").friction[0] = v


class Lift(Cycle):
    def __init__(self, r, camera, plan):
        super().__init__(r)
        h, t = plan["height_mm"], plan["hold_ms"]
        if plan["action"] != "cycle" or not (40 <= h <= 90 and 1000 <= t <= 3000):
            raise ValueError("抬放参数无效")
        self.h = h
        start = time.monotonic()
        self.shift = locate(camera.render(0))
        r.path = solve_path(r, self.shift, h / 1000.0)
        self.cap = min(36, 114 - h)
        self.extra = solve_path(r, self.shift, (h + self.cap) / 1000.0) - r.path
        self.ref = None
        self.trim = 0.0
        self.goal = 0.0
        self.max_trim = 0.0
        self.feedback_frames = 0
        self.frame_tick = 1000
        self.max_gap = 0
        self.solve_ms = round((time.monotonic() - start) * 1000, 2)
        self.hold_end = 1000 + round(t / 5)
        self.sequence = Cycle.sequence[:4] + [
            (self.hold_end, 42, "保持"),
            (self.hold_end + 300, 20, "下放"),
            (self.hold_end + 600, 0, "松开"),
            (self.hold_end + 800, 0, "复核"),
        ]
        self.hold = []
        self.min_friction = 1.0
        self.peak_force = 0

    def feedback(self, image):
        if not 1000 <= self.i <= self.hold_end:
            return
        feature = self.marker_fn(image) if hasattr(self, "marker_fn") else marker(image)
        if feature is None:
            return
        if self.ref is None:
            self.ref = feature
        self.max_gap = max(self.max_gap, (self.i - self.frame_tick) * 5)
        self.frame_tick = self.i
        self.feedback_frames += 1
        # Feedback is bounded, and uses only the last available overhead RGB.
        delta = (feature - self.ref) * 2.1
        self.goal = min(self.cap, max(0.0, self.trim + 0.45 * (delta - 3.5)))

    def tick(self):
        if self.i == 1040:
            self.r.mu(CASES[self.r.scene_id][2])
        self.i += 1
        r = self.r
        p = a = 0
        for end, b, self.stage in self.sequence:
            if self.i <= end:
                break
            p, a = end, b
        v = (self.i - p) / (end - p)
        r.waypoint(a + (b - a) * v * v * (3 - 2 * v))
        if self.i >= 1000 and self.i <= self.hold_end:
            self.trim += max(-0.24, min(0.24, self.goal - self.trim))
            self.max_trim = max(self.max_trim, self.trim)
        if self.trim and self.i <= self.hold_end + 300:
            u = a + (b - a) * v * v * (3 - 2 * v)
            k = min(int(u), 41)
            q = (
                r.target[r.arms]
                + (self.extra[k] + (u - k) * (self.extra[k + 1] - self.extra[k]))
                * self.trim
                / self.cap
            )
            r.target[r.arms] = q
        r.step(5)
        # Ground truth is used only for scoring, not planning.
        self.peak = max(self.peak, r.height())
        self.channels.update(np.flatnonzero(r.d.sensordata > 0))
        if 1000 <= self.i <= self.hold_end:
            self.hold.append(r.height() * 1000)
            f = r.forces()
            self.bilateral &= min(f.values()) > 0.05
            self.peak_force = max(self.peak_force, max(f.values()))
            block = r.m.geom("block").id
            for ct in r.d.contact:
                if block in ct.geom:
                    self.min_friction = min(self.min_friction, float(ct.friction[0]))
        return self.i >= self.sequence[-1][0]

    def result(self):
        r = self.r
        _, dy, mu, *_ = CASES[r.scene_id]
        off = 1000 * np.linalg.norm(r.d.body("payload").xpos[:2] - [0.594, dy / 1000])
        err = max(abs(np.array(self.hold) - self.h))
        ok = (
            self.bilateral
            and err <= 15
            and abs(r.height()) < 0.005
            and off < 25
            and not r.contacts()
        )
        return dict(
            success=bool(ok),
            scene=r.scene_id,
            target_mm=self.h,
            hold_ms=(self.hold_end - 1000) * 5,
            initial_y_mm=dy,
            observed_y_mm=round(self.shift * 1000, 2),
            friction=mu,
            feedback_frames=self.feedback_frames,
            max_feedback_gap_sim_ms=self.max_gap,
            trim_mm=round(self.max_trim, 2),
            contact_mu_min=round(self.min_friction, 3),
            vision_ik_ms=self.solve_ms,
            peak_mm=round(1000 * self.peak, 2),
            hold_min_mm=round(min(self.hold), 2),
            hold_max_error_mm=round(float(err), 2),
            hold_force_peak_N=round(self.peak_force, 2),
            bilateral=bool(self.bilateral),
            release_offset_mm=round(float(off), 2),
            touch_channels=len(self.channels),
        )
