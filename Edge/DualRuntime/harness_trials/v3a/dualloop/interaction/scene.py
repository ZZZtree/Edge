"""MuJoCo fixture with a sliding/hinged handle and an independent push button."""

import mujoco as mj
import numpy as np

CAMS = np.array([[-0.24, -1.04, 0.28], [0.24, -1.04, 0.20], [0, -0.90, 0.46]])
W, H = 384, 288
F = H / 2 / np.tan(np.deg2rad(26))
CAMS_XML = "".join(
    f'<camera pos="{x} {y} {z}" xyaxes="1 0 0 0 0 1" fovy="52"/>' for x, y, z in CAMS
)


class Scene:
    def __init__(self):
        self.m = m = mj.MjModel.from_xml_string(
            f"""<mujoco>
        <compiler angle="radian"/>
        <option gravity="0 0 0" timestep=".002"/>
        <visual><quality offsamples="0"/><global offwidth="{W}" offheight="{H}"/></visual>
        <worldbody>{CAMS_XML}
        <light pos="0 -1 1" dir="0 1 -1" castshadow="false"/>
        <geom type="box" pos="0 .09 .32" size=".69 .02 .34" rgba=".29 .34 .4 1"/>
        <body name="door">
        <joint type="slide" axis="0 -1 0" damping="1.5" armature=".04"/>
        <joint type="hinge" axis="0 0 1" damping=".03" armature=".003"/>
        <geom type="box" size=".14 .015 .10" pos="0 .041 0" mass=".32" rgba=".5 .49 .45 1" contype="0" conaffinity="0"/>
        <geom name="bar" type="box" size=".05 .012 .012" mass=".06" rgba=".95 .24 .06 1"/>
        <site size=".001" rgba="0 0 0 0"/>
        </body>
        <body name="switch">
        <joint type="slide" axis="0 1 0" damping="2" armature=".04"/>
        <geom name="button" type="sphere" size=".021" mass=".08" rgba=".95 .24 .06 1"/>
        <site size=".001" rgba="0 0 0 0"/>
        </body>
        </worldbody></mujoco>"""
        )
        self.d = mj.MjData(m)
        self.r = mj.Renderer(m, H, W)

    def reset(self, seed, ood=False, stress=False):
        g = np.random.default_rng(seed)
        u = g.uniform
        self.kind = seed % 3  # slide, left hinge, right hinge
        self.radius = u(0.16, 0.205) if ood else u(0.21, 0.35)
        self.sign = [0, 1, -1][self.kind]
        m = self.m
        self.stress = stress
        self.shake_seed = seed + 50000
        self.strip = int(np.random.default_rng(seed + 80000).integers(65, 320))
        m.cam_pos[:] = CAMS
        x = u(-0.115, 0.115)
        y = u(-0.065, 0.005)
        z = u(0.235, 0.365)
        direction = g.choice([-1, 1])
        m.body_pos[1] = [x, y, z]
        m.body_pos[2] = [x + direction * u(0.18, 0.24), y, z + u(-0.085, 0.085)]
        m.jnt_pos[1] = [-self.sign * self.radius, 0, 0]
        m.geom("bar").size[:] = [
            u(0.035, 0.046) if ood else u(0.046, 0.070),
            0.011,
            u(0.011, 0.017),
        ]
        a = u(0, np.pi) if ood else g.choice([0, np.pi / 2]) + u(-0.18, 0.18)
        m.geom("bar").quat[:] = [np.cos(a / 2), 0, np.sin(a / 2), 0]
        m.geom("button").size[0] = u(0.017, 0.031)
        m.geom_rgba[-2:, :3] = [u(0.75, 1), u(0.12, 0.32), u(0.02, 0.10)]
        if stress in ("short", "combined"):
            m.geom("bar").size[:] = [u(0.021, 0.034), 0.012, u(0.016, 0.021)]
        self.rewind()

    def rewind(self):
        self.rng = np.random.default_rng(self.shake_seed)
        mj.mj_resetData(self.m, self.d)
        mj.mj_forward(self.m, self.d)

    def rgb(self):
        out = []
        if self.stress in ("jitter", "combined"):
            self.m.cam_pos[:] = CAMS + self.rng.normal(0, 0.003, (3, 3))
            mj.mj_forward(self.m, self.d)
        for i in range(3):
            self.r.update_scene(self.d, camera=i)
            im = self.r.render()
            if self.stress in ("occlusion", "combined") and i == 2:
                # Thin vertical occluder in the head view, independent of the object.
                im[:, self.strip : self.strip + 10] = 40
            out.append(im)
        return out

    def latch(self, p):
        # Virtual coupler is part of the test fixture. No true position returned.
        distances = np.linalg.norm(self.d.site_xpos - p, axis=1)
        self.i = int(distances.argmin())
        return distances[self.i] < 0.022

    def drive(self, path):
        m, d = self.m, self.d
        peak = 0.0
        for p in path:
            d.qfrc_applied[:] = 0
            delta = p - d.site_xpos[self.i]
            peak = max(peak, float(np.linalg.norm(delta)))
            mj.mj_applyFT(
                m,
                d,
                160 * delta,
                np.zeros(3),
                d.site_xpos[self.i],
                self.i + 1,
                d.qfrc_applied,
            )
            # Lock the unused joint of the fixture.
            locked = int(self.kind == 0)
            d.qfrc_applied[locked] = 0
            mj.mj_step(m, d)
            d.qvel[locked] = d.qpos[locked] = 0
            mj.mj_forward(m, d)
            if peak > 0.033:
                break
        return peak

    def progress(self):
        if self.i:
            return self.d.qpos[2]
        return (
            self.d.qpos[0]
            if not self.kind
            else -self.sign * self.radius * self.d.qpos[1]
        )
