"""Simulation only. Two arms share one MuJoCo world and a single clock."""

from . import demo
from whole_v2 import Bench, scene, txt
import numpy as np, mujoco as mj, copy, time, json, sys
from pathlib import Path
from xml.etree import ElementTree as ET


def build(i, joined=False, left=None):
    def add(root):
        scene(i)(root)
        w = root.find("worldbody")
        r = w.find("body[@name='object']")
        if joined == "drawer":
            from scipy.spatial.transform import Rotation

            l = ET.SubElement(w, "body", name="left_item", pos=".435 .321 -.210")
            ET.SubElement(
                l,
                "joint",
                name="slide",
                type="slide",
                axis="-1 0 0",
                range="0 .118",
                limited="true",
                solreflimit=".006 1",
                damping="1",
                frictionloss=".06",
            )
            tip = copy.deepcopy(r.find("geom"))
            tip.set(
                "quat",
                txt(
                    (
                        Rotation.from_euler("z", -122, degrees=True)
                        * Rotation.from_euler("y", 90, degrees=True)
                    ).as_quat()[[3, 0, 1, 2]]
                ),
            )
            l.append(tip)

            def plate(pos, half):
                ET.SubElement(
                    l,
                    "geom",
                    type="box",
                    pos=txt(pos),
                    size=txt(half),
                    mass=".015",
                    rgba=".26 .53 .68 1",
                    friction="1 .003 .0001",
                )

            plate([0.101, 0, 0], [0.101, 0.008, 0.008])
            plate([0.203, -0.32, -0.019], [0.012, 0.345, 0.004])
            plate([0.203, -0.642, -0.019], [0.092, 0.106, 0.004])
            for sign in [-1, 1]:
                plate([0.203 + 0.09 * sign, -0.642, -0.005], [0.002, 0.106, 0.011])
                plate([0.203, -0.642 + 0.104 * sign, -0.005], [0.09, 0.002, 0.011])
        elif joined:
            g = r.find("geom")
            r.remove(g)
            from scipy.spatial.transform import Rotation

            for sign in (1, -1):
                tip = copy.deepcopy(g)
                tip.set("pos", txt([0, 0.321 * sign, 0]))
                tip.set(
                    "quat",
                    txt(
                        (
                            Rotation.from_euler("z", -122 * sign, degrees=True)
                            * Rotation.from_euler("y", 90, degrees=True)
                        ).as_quat()[[3, 0, 1, 2]]
                    ),
                )
                r.append(tip)
            ET.SubElement(
                r,
                "geom",
                type="box",
                size=".008 .321 .008",
                mass=".0035",
                rgba=".2 .6 .8 1",
            )
        else:
            if left is not None and left != i:
                scratch=copy.deepcopy(root)
                scratch.find("worldbody").remove(scratch.find("worldbody/body[@name='object']"))
                scene(left)(scratch)
                l=scratch.find("worldbody/body[@name='object']")
            else:
                l=copy.deepcopy(r)
            l.set("name", "left_item")
            w.append(l)

    return add


class Dual:
    def __init__(self, out, i, joined=False, left=None, customize=None):
        self.i = i
        self.joined = joined is True
        self.drawer = joined == "drawer"
        builder=build(i, joined,left)
        def prepare(root):
            builder(root)
            if customize: customize(root)
        self.b = b = Bench(i, prepare)
        self.m = m = b.m
        self.body = [m.body("object" if self.joined else "left_item").id, b.obj]
        self.arm = np.where((b.idx < 54) & (b.idx % 27 < 7))[0]
        self.gains = m.actuator_gainprm[:, 0]
        mirror = np.ones(27)
        mirror[[0, 2, 4, 6]] = -1
        with np.load(Path(out) / f"{i}.npz") as seed:
            self.pose = seed["pose"]
            self.home = np.stack([seed["home"] * mirror, seed["home"]])
            self.path = np.stack([seed["cmd"] * mirror, seed["cmd"]])
            self.stages = seed["stages"]
        self.left_pose=self.pose
        if left is not None:
            if joined: raise ValueError("separate objects only")
            with np.load(Path(out)/f"{left}.npz") as seed:
                if len(seed['cmd'])!=len(self.stages): raise ValueError("duration")
                self.left_pose=seed['pose']
                self.path[0]=seed["cmd"]*mirror
                self.home[0]=seed["home"]*mirror
        self.cmd = self.home.copy()
        self.goal = np.zeros(m.nq)
        self.dt = m.opt.timestep
        self.geoms = [m.body(j).name for j in m.geom_bodyid]
        self.ends = [m.body(i).geomadr[0] for i in self.body]
        if self.joined:
            self.ends[1] += 1
        self.geom_body = m.geom_bodyid
        self.snapshots = []
        if self.drawer:
            b.robot.ignored.update(
                frozenset((v, "left_item"))
                for v in self.geoms
                if v[:4] in ("l_tf", "l_if", "l_mf", "l_rf", "l_lf")
            )

    def reset(self, shift=(0.0, 0.0)):
        self.d = d = mj.MjData(self.m)
        self.cmd = self.home.copy()
        d.qpos[:54] = self.home.ravel()
        for j, id in enumerate(self.body):
            if self.drawer and j == 0:
                continue
            pose = (self.left_pose if j==0 else self.pose).copy()
            if j == 0:
                pose[1] *= -1
                pose[6] *= -1
            if self.joined:
                pose[1] = 0
                pose[3:] = [1, 0, 0, 0]
            pose[:2] += (np.array(shift)[j] if np.ndim(shift)==2 else np.array(shift)) * 0.001
            pose[2] += 0.0003
            adr = self.m.jnt_qposadr[self.m.body_jntadr[id]]
            d.qpos[adr : adr + 7] = pose
        mj.mj_forward(self.m, d)
        self.ticks = 0
        self.snapshots = []
        self.monitor = None
        self.events = []
        self.tail = []
        self.collision = None
        self.path_cmd = self.path
        for _ in range(210):
            self.step()
        self.heights = self.z()
        self.ticks = 0
        self.tail = self.tail[-1:]
        self.snapshots = []

    def z(self):
        return self.d.geom_xpos[self.ends, 2].copy() * 1000

    def step(self):
        d = self.d
        b = self.b
        self.goal[:54] = self.cmd.ravel()
        u = self.goal[b.idx] + d.qfrc_bias[b.bias] / self.gains
        a = self.arm
        u[a] += 1.5 * (self.goal[b.idx[a]] - d.qpos[b.idx[a]])
        d.ctrl[:] = u
        mj.mj_step(self.m, d)
        self.ticks += 1
        if d.warning.number.any():
            raise RuntimeError("unstable")
        fingers = [0, 0]
        table = [False, False]
        for ga, gb in d.contact.geom:
            x, y = self.geoms[ga], self.geoms[gb]
            for n, item, arm in [
                (0, "left_item" if not self.joined else "object", "l_"),
                (1, "object", "r_"),
            ]:
                if x == item or y == item:
                    other = y if x == item else x
                    if other.startswith(arm):
                        f = other[2:4]
                        fingers[n] |= (
                            1
                            if f == "tf"
                            else (2 if f in ("if", "mf", "rf", "lf") else 0)
                        )
                    if other == "table":
                        table[n] = True
            if (
                (x.startswith("l_") and y.startswith("r_"))
                or (x.startswith("r_") and y.startswith("l_"))
                or (
                    "table" in (x, y)
                    and (x.startswith(("l_", "r_")) or y.startswith(("l_", "r_")))
                )
            ):
                self.collision = (self.ticks, x, y)
                raise RuntimeError(str(self.collision))
        self.tail.append((fingers, table))
        if self.monitor:
            self.monitor(self)
        if self.ticks % 40 == 0:
            self.snapshots.append(d.qpos.copy())

    def advance(self, indices, start=0, end=None):
        for t in range(start, len(self.stages) if end is None else end):
            for j in indices:
                self.cmd[j] = self.path_cmd[j, t]
            self.step()

    def status(self):
        last = self.tail[-210::5]
        return [
            (
                int(sum(v[0][j] == 3 for v in last)),
                round(float(h), 2),
                bool(self.tail[-1][1][j]),
            )
            for j, h in enumerate(self.z() - self.heights)
        ]
