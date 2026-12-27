"""Simulated tabletop storage. Coordinates in layout use millimeters."""

from FlowDesk import (
    Desk,
    PoseArm,
    T,
    scene,
    txt,
    rgba,
    sizes,
    configure,
    attempt,
    Servo,
)
from sense3 import detect
from slant import candidates
from brain_trial import score
from scipy.spatial.transform import Rotation as R
import numpy as np, mujoco as mj, xml.etree.ElementTree as E
import copy, time, sys, json

CAT = {
    103: ("绿色饮料罐", 49, 121, "#21bd86"),
    101: ("黄色细柱", 19, 82, "#ffb523"),
    105: ("带把手的杯子", 34, 99, "#bb6cf1"),
    5: ("蓝色方盒", 32, 96, "#3485f5"),
}
for i, (_, w, h, _) in CAT.items():
    sizes[i] = (w, h)


def layout(seed=0, cup=False):
    rng = np.random.default_rng(seed)

    def j(n):
        return int(rng.integers(-n, n + 1)) if seed else 0

    objects = {
        103: [-85 + j(13), 85 + j(10), j(28)],
        101: [-80 + j(10), -90 + j(9), j(24)],
    }
    bins = {
        "盘": [55 + j(10), 90 + j(5), 70, 79, 5],
        "盒": [55 + j(10), -89 + j(5), 74, 80, 30],
    }
    if cup:
        objects = {105: [15 + j(8), 10 + j(7), 30 + j(10)]}
        bins = {"盘": [90 + j(5), 12 + j(7), 48, 72, 5]}
    return objects, bins


def box(body, pos, size, color):
    E.SubElement(
        body,
        "geom",
        type="box",
        solref=".004 1",
        priority="1",
        condim="6",
        friction="0.9 0.003 0.001",
        pos=txt(np.array(pos) / 1000),
        size=txt(np.array(size) / 1000),
        rgba=txt(color),
    )


class World(PoseArm):
    picture = Desk.picture

    def __init__(self, objects, bins, i):
        self.bins = bins
        self.objects = objects
        self.order = [j for j in objects if j != i] + [i]

        def build(root):
            scene(i)(root)
            world = root.find("worldbody")
            from wrist_rig import mount
            mount(world)
            target = world.find("body[@name='object']")
            for name, (x, y, w, h, l) in bins.items():
                binbody = E.SubElement(
                    world,
                    "body",
                    name="tray" if name == "盘" else "bin",
                    pos=txt(T + [x / 1000, y / 1000, 0]),
                )
                color = [0.08, 0.4, 0.86, 1] if name == "盘" else [0.88, 0.1, 0.18, 1]
                box(binbody, [0, 0, 2], [w + 4, h + 4, 2], color)
                for s in [-1, 1]:
                    box(binbody, [s * (w + 2), 0, 4 + l / 2], [2, h + 4, l / 2], color)
                    box(binbody, [0, s * (h + 2), 4 + l / 2], [w, 2, l / 2], color)
            for j in self.order[:-1]:
                x, y, yaw = objects[j]
                _, w, h, c = CAT[j]
                b = E.Element(
                    "body",
                    name=f"prop{j}",
                    pos=txt(T + np.array([x, y, w / 2 + 0.3]) / 1000),
                    quat=txt(
                        R.from_euler("z", yaw + 90, degrees=True).as_quat()[
                            [3, 0, 1, 2]
                        ]
                    ),
                )
                E.SubElement(b, "joint", type="free", damping=".0005")
                E.SubElement(
                    b,
                    "geom",
                    type="cylinder" if j != 5 else "box",
                    size=txt(np.array([w, w, h] if j == 5 else [w, h]) / 2000),
                    quat=".70710678 0 .70710678 0",
                    mass=".00356223",
                    rgba=txt(rgba(c)),
                )
                world.insert(list(world).index(target), b)
            if 105 in objects:
                cup = target if i == 105 else world.find("body[@name='prop105']")
                # Solid collision proxy with a physical loop handle and decorative inner rim.
                for x, y, sx, sy in [(0, 34, 24, 3), (-21, 24, 3, 10), (21, 24, 3, 10)]:
                    E.SubElement(
                        cup,
                        "geom",
                        type="box",
                        size=txt(np.array([sx, 3, sy]) / 1000),
                        pos=txt(np.array([x, 0, y]) / 1000),
                        mass=".00007",
                    )

        super().__init__(i, build)
        self.m.geom_rgba[self.mask] = rgba(CAT[i][3])
        self.other = [self.m.body(f"prop{j}").id for j in self.order[:-1]]
        for j in self.order[:-1]:
            for n in ("table", "tray", "bin"):
                self.robot.ignored.add(frozenset((n, f"prop{j}")))
        self.seed = 9204735
        x, y, yaw = objects[i]
        self.reset(dict(pose=[0, False, yaw, x, y]))
        for _ in range(60):
            self.step(self.d, self.start, np.zeros(20))
        self.initial_time = self.d.time
        self.origin = self.d.xpos[self.obj].copy()
        self.m.vis.global_.offwidth = 1000
        self.m.vis.global_.offheight = 640
        self.carry_requested = False

    def capture(self, data):
        import os
        if getattr(self,"vision",os.getenv("CROWD_VISION","marked")) != "marked":
            from raw_pose import prepare
            prior=None
            initial=data.time<=self.initial_time+1e-6
            if not initial and getattr(self,"anchor",None) is not None:
                stamp,prior=self.track
                if data.time<=stamp or data.time-stamp>0.65 or prior is None:
                    prior=self.anchor
            old_time = getattr(self, "_prbf_prepare_time", None)
            self._prbf_prepare_time = data.time
            try:
                return prepare(
                    super().capture(data),
                    CAT[self.i][3],
                    initial,
                    prior,
                    getattr(self, "rig_policy", "original"),
                    observer=getattr(self, "prbf_prepare_observer", None),
                    workspace=getattr(self,"prbf_workspace",None),
                )
            finally:
                self._prbf_prepare_time = old_time
        saved = self.m.geom_rgba.copy()
        try:
            self.m.geom_rgba[self.mask] = [0.94, 0.08, 0.04, 1]
            ids = self.other + [
                self.m.body("tray" if k == "盘" else "bin").id for k in self.bins
            ]
            self.m.geom_rgba[np.isin(self.m.geom_bodyid, ids)] = [0.35, 0.4, 0.45, 1]
            return super().capture(data)
        finally:
            self.m.geom_rgba[:] = saved

    def observe(self,d):
        obs=super().observe(d)
        if getattr(self,"anchor",None) is not None:
            self.track=(d.time,obs["xyz"] if obs else None)
        return obs

    def canonical(self, q):
        return np.r_[
            q[: -7 * len(self.order)],
            np.concatenate(
                [
                    q[-7 * len(self.order) :].reshape(-1, 7)[self.order.index(i)]
                    for i in self.objects
                ]
            ),
        ]


def transfer(b, goal, offset=0, record=None, release=20, retreat=True):
    d = copy.copy(b.d)
    a = b.robot
    x, y, width, height, lip = b.bins[goal]
    delta = T[:2] + np.array([x + offset, y]) / 1000 - d.xpos[b.obj, :2]
    w = d.body("r_arm_link7")
    rot = w.xquat.copy()
    pos = w.xpos.copy()
    rel = d.xpos[b.obj] - pos
    q = b.start.copy()
    q[27:34] = d.qpos[27:34]
    q[34:54] = b.end
    top = pos + np.r_[delta, 0]
    bottom = top.copy()
    bottom[2] += T[2] + (4 + sizes[b.i][0] / 2 + release) / 1000 - d.xpos[b.obj, 2]
    b.backroute = [q.copy()]
    lost = 0
    for phase, n, dest, grip in [
        (
            "transport",
            getattr(b, "travel", 12 if b.i == 101 else (26 if goal == "盘" else 22)),
            top,
            b.end,
        ),
        ("lower", 4 if b.i == 101 else 14, bottom, b.end),
        ("release", 1, bottom, b.pre),
        ("retreat", 14, top, b.pre),
        ("settle", 1, top, b.pre),
    ]:
        for j in range(n):
            t = (j + 1) / n
            xyz = pos + (dest - pos) * (3 * t * t - 2 * t * t * t)
            nxt = q.copy() if n == 1 else a.solve("r", (xyz, rot), q)
            if nxt is None:
                return phase + "_ik" + str(j) + str(a.contacts(a.d)), d
            nxt[34:54] = grip
            if max(abs(nxt[27:34] - q[27:34])) > 0.25 or a.check(a.path(q, nxt)):
                return phase + "_collision", d
            N = {"release": 320, "settle": 900}.get(phase, 36)
            for k in range(1, N + 1):
                v = q + (nxt - q) * k / N
                b.step(d, v, v[34:54])
                if d.warning.number.any():
                    return "unstable", d
                if k % 4 == 0:
                    g, bad, _ = score(b, d, b.origin)
                    if bad:
                        return phase + "_contact" + str(a.contacts(d)), d
                    if phase in ("transport", "lower"):
                        lost = 0 if g else lost + 1
                        if (
                            lost > 6
                            and np.linalg.norm((d.xpos[b.obj] - w.xpos) - rel) > 0.014
                        ):
                            return phase + "_lost", d
                if record and k % 33 == 0:
                    record(phase, d)
            if phase == "transport":
                b.backroute.append(nxt.copy())
            q = nxt
        pos = dest
    if record and getattr(b,"prbf_workspace",None):record("verify",d)
    return verify(b, d, b.i, goal), d


def verify(b, d, i, goal, up=False):
    name = b.scene_names[i] if hasattr(b, "scene_names") else ("object" if i == b.i else f"prop{i}")
    obj = d.body(name)
    x, y, w, h, l = b.bins[goal]
    p = (obj.xpos - T) * 1000 - [x, y, 4]
    A = obj.xmat.reshape(3, 3)
    r, L = np.array(sizes[i]) / 2
    ext = np.abs(A[:, 0]) * L + (
        np.abs(A[:, 1:]).sum(axis=1) * r
        if i == 5
        else np.sqrt(np.maximum(0, 1 - A[:, 0] ** 2)) * r
    )
    if up and A[2, 0] < 0.996:
        return "not_upright"
    if (abs(p[:2]) + ext[:2] > [w, h]).any() or abs(p[2] - ext[2]) > 2:
        return "outside"
    if goal == "盒" and p[2] >= l:
        return "above_rim"
    pairs = [
        set((b.robot.names[g], b.robot.names[f]))
        for g, f in d.contact.geom
        if name in (b.robot.names[g], b.robot.names[f])
    ]
    if not pairs or any(
        ("tray" if goal == "盘" else "bin") not in pair for pair in pairs
    ):
        return "unsupported"
    v = d.qvel[b.m.jnt_dofadr[b.m.body(name).jntadr[0]] :][:6]
    return (
        "ok"
        if np.linalg.norm(v[:3]) < 0.012 and np.linalg.norm(v[3:]) < 0.3
        else "moving"
    )


def probe(i, seed=0):
    objects, bins = layout(seed, i == 105)
    b = World(objects, bins, i)
    try:
        o = detect(b.capture(b.d), b.seed, 0.255, True)
        print(i, o, flush=True)
        k = configure(b, o, 2)
        for v in [[0] * 6, [0, 0, 0, 0, 0, -2]] + list(candidates(b, o, k, False)):
            b.elbow_search = bool(v[0])
            orig = b.d
            r = attempt(b, o, v, True, carry=False)
            print(v, r["reason"], r["audit_ok"], flush=True)
            if r["accept"] and r["audit_ok"]:
                for g in bins:
                    for z in [20, 40, 55]:
                        status, d = transfer(b, g, release=z)
                        print(
                            g,
                            z,
                            status,
                            np.round((d.xpos[b.obj] - T) * 1000, 1),
                            flush=True,
                        )
                        if status == "ok":
                            break
                break
            b.d = orig
    finally:
        b.close()


if __name__ == "__main__":
    probe(int(sys.argv[1]))
