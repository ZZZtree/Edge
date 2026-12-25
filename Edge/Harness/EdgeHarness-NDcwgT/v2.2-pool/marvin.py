"""Marvin 021Pro, simulation only. Public joint angles in radians."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "deps"))
import numpy as np
import mujoco as mj
import xml.etree.ElementTree as ET
import math

BASE = ROOT / "model/Mujoco/fixture_marvin_5dof_021pro_sim.xml"
FINGERS = ["tf", "if", "mf", "rf", "lf"]


def hand_names(side):
    return [
        side + "_" + f + "_" + j + "_joint"
        for f in FINGERS
        for j in (
            ["cmp", "cmr", "mpr", "pip"] if f == "tf" else ["mpp", "mpr", "pip", "dip"]
        )
    ]


def arm_names(side):
    return [side + "_arm_joint" + str(i) for i in range(1, 8)]


def project16(rad):
    """Diagnostic only, mirrors the vendor's logical 20 -> 16 map. No bus output."""
    q = np.asarray(rad, dtype=float)
    if q.shape != (20,) or not np.isfinite(q).all():
        raise ValueError("expected 20 finite radians")
    v = np.r_[q[[3, 2, 0, 1, 4, 5, 8, 9, 12, 13, 16, 17]], q[6::4] + q[7::4]]
    return np.clip(
        v,
        np.deg2rad([-20] * 4 + [-26, -5] * 4 + [0] * 4),
        np.deg2rad([90] * 4 + [26, 90] * 4 + [180] * 4),
    )


def make_model(customize=None):
    tree = ET.parse(BASE)
    r = tree.getroot()
    r.find("compiler").set("meshdir", str(BASE.parent.parent / "meshes") + "/")
    for el in r.findall("include"):
        el.set("file", str(BASE.parent / el.get("file")))
    world = r.find("worldbody")
    for light in world.findall("light"):
        world.remove(light)
    r.find("visual/headlight").attrib.update(
        diffuse=".68 .68 .68", ambient=".48 .48 .48"
    )
    ET.SubElement(r.find("visual"), "global", offwidth="1280", offheight="960")
    ET.SubElement(
        r.find("asset"),
        "texture",
        type="skybox",
        builtin="gradient",
        rgb1=".53 .64 .78",
        rgb2=".92 .95 .99",
        width="256",
        height="1536",
    )
    world.find("geom[@name='floor']").set("rgba", ".46 .55 .66 1")
    table = world.find("body[@name='table']")
    table.set("pos", ".69 0 -1")
    table.find("geom").attrib.update(size=".31 .64 .015", rgba=".75 .79 .85 1")
    for sy in [-1, 1]:
        for sx in [-1, 1]:
            ET.SubElement(
                table,
                "geom",
                type="box",
                pos=f"{sx*.26} {sy*.59} .37",
                size=".022 .022 .37",
                rgba=".2 .28 .37 1",
            )
    for s in ["l", "r"]:
        # Fixed mounting collars overlap link 1 in the source CAD.
        for g in world.find("body[@name='" + s + "_arm_link0']").findall("geom"):
            g.attrib.update(contype="0", conaffinity="0")
    for g in world.findall(".//geom"):
        if g.get("type") == "mesh" and g.get("group") != "1":
            g.set("group", "3")
    for j in world.findall(".//joint"):
        if "arm_joint" in j.get("name", ""):
            j.set("damping", str([40, 36, 26, 24, 7, 7, 6][int(j.get("name")[-1]) - 1]))
    for a in r.findall("actuator/position"):
        if "arm_joint" in a.get("joint"):
            a.set(
                "kp",
                str(
                    [1500, 1500, 1050, 1000, 400, 400, 350][int(a.get("joint")[-1]) - 1]
                ),
            )
    # No welds, mocap or position overrides for the payload.
    b = ET.SubElement(world, "body", name="payload", pos=".594 0 -.155")
    ET.SubElement(b, "freejoint", name="payload_free")
    ET.SubElement(
        b,
        "geom",
        type="box",
        name="block",
        size=".095 .080 .080",
        mass=".16",
        friction="1 .005 .0001",
        rgba=".94 .245 .125 1",
        solref=".004 1",
    )
    if customize is not None:
        customize(r, world, table, b)
    return mj.MjModel.from_xml_string(ET.tostring(r, encoding="unicode"))


class Robot:
    def __init__(self, backend="mujoco", *, customize=None):
        if backend != "mujoco":
            raise NotImplementedError("仅支持仿真，未接入硬件")
        self.m = m = make_model(customize)
        self.d = mj.MjData(m)
        self.groups = {s + "_arm": arm_names(s) for s in "lr"}
        self.groups.update({s + "_hand": hand_names(s) for s in "lr"})
        self.groups["neck"] = ["neck_1_joint", "neck_2_joint"]
        self.names = sum(self.groups.values(), [])
        self.ids = {m.joint(int(m.actuator_trnid[i, 0])).name: i for i in range(m.nu)}
        assert (
            set(self.ids) == set(self.names)
            and len(self.names) == 56
            and m.nsensor == 540
        )
        self.arms = [self.ids[n] for s in "lr" for n in arm_names(s)]
        self.jids = m.actuator_trnid[:, 0].copy()
        self.qidx = m.jnt_qposadr[self.jids]
        self.path = np.loadtxt(ROOT / "grasp.csv", delimiter=",")
        self.touch_ids = {
            s: np.array(
                [i for i in range(m.nsensor) if m.sensor(i).name.startswith(s + "_")]
            )
            for s in "lr"
        }
        if self.path.shape != (43, 14) or not np.isfinite(self.path).all():
            raise ValueError("invalid IK path")
        for j, i in enumerate(self.arms):
            lo, hi = self.bounds(m.joint(self.jids[i]).name)
            if not (lo <= self.path[:, j].min() <= self.path[:, j].max() <= hi):
                raise ValueError("IK outside limits")
        self.rest = np.zeros(m.nu)
        self.rest[self.arms] = self.path[0]
        self.rest[self.ids["neck_2_joint"]] = 0.38
        self.reset()

    def reset(self):
        mj.mj_resetData(self.m, self.d)
        self.target = self.rest.copy()
        self.d.qpos[self.qidx] = self.target
        self.d.ctrl[:] = self.target
        mj.mj_forward(self.m, self.d)

    def bounds(self, name):
        i = self.ids[name]
        r = self.m.jnt_range[self.jids[i]]
        c = self.m.actuator_ctrlrange[i]
        return max(r[0], c[0]), min(r[1], c[1])

    def set_positions(self, values):
        new = self.target.copy()
        for name, v in values.items():
            lo, hi = self.bounds(name)
            if not math.isfinite(v) or not lo <= v <= hi:
                raise ValueError(name + " 超出关节范围")
            new[self.ids[name]] = v
        self.target = new

    def set_joint(self, name, angle_rad):
        self.set_positions({name: angle_rad})

    def positions(self):
        return dict(
            zip(
                self.names,
                self.d.qpos[[self.m.joint(n).qposadr[0] for n in self.names]].copy(),
            )
        )

    def tactile(self, side):
        return self.d.sensordata[self.touch_ids[side]].copy()

    def step(self, n=1):
        # Gravity compensation in the simulation controller.
        self.d.ctrl[:] = np.clip(
            self.target + self.d.qfrc_bias[self.jids] / self.m.actuator_gainprm[:, 0],
            *self.m.actuator_ctrlrange.T,
        )
        mj.mj_step(self.m, self.d, nstep=n)
        if np.any(self.d.warning.number) or not np.isfinite(self.d.qpos).all():
            raise RuntimeError("物理计算异常，请重置场景")

    def waypoint(self, t):
        if not 0 <= t <= len(self.path) - 1:
            raise ValueError("invalid waypoint")
        i = min(int(t), len(self.path) - 2)
        self.target[self.arms] = self.path[i] + (t - i) * (
            self.path[i + 1] - self.path[i]
        )

    def height(self):
        return float(self.d.body("payload").xpos[2] + 0.155)

    def contacts(self):
        sides = set()
        for c in self.d.contact:
            a, b = (self.m.body(self.m.geom(int(k)).bodyid[0]).name for k in c.geom)
            if "payload" in (a, b):
                name = b if a == "payload" else a
                if name.startswith(("r_", "l_")):
                    sides.add(name[0])
        return sides

    def grip(self, side, amount):
        if side not in ("l", "r") or not 0 <= amount <= 1:
            raise ValueError("invalid hand or fraction")
        angles = [0.6, 0.22, 0.46, 0.45] + [0, 0.88, 1.12, 0.74] * 4
        self.set_positions(dict(zip(hand_names(side), np.array(angles) * amount)))

    def forces(self):
        result = {"l": 0.0, "r": 0.0}
        force = np.zeros(6)
        block = self.m.geom("block").id
        for i, c in enumerate(self.d.contact):
            if block not in c.geom:
                continue
            other = c.geom[1] if c.geom[0] == block else c.geom[0]
            side = self.m.body(self.m.geom_bodyid[other]).name[:2]
            if side in ("l_", "r_"):
                mj.mj_contactForce(self.m, self.d, i, force)
                result[side[0]] += float(force[0])
        return result


class Cycle:
    # End tick, path index, label. Each tick advances five 1ms steps.
    sequence = [
        (200, 0, "就位"),
        (500, 20, "双手合拢"),
        (700, 20, "夹持"),
        (1000, 42, "抬升"),
        (1400, 42, "保持"),
        (1700, 20, "下放"),
        (2000, 0, "松开"),
        (2200, 0, "复核"),
    ]

    def __init__(self, r):
        r.reset()
        self.r = r
        self.i = 0
        self.peak = 0
        self.min_hold = 1.0
        self.bilateral = True
        self.channels = set()
        self.stage = "就位"

    def tick(self):
        self.i += 1
        r = self.r
        p = a = 0
        for end, b, self.stage in self.sequence:
            if self.i <= end:
                break
            p, a = end, b
        v = (self.i - p) / (end - p)
        r.waypoint(a + (b - a) * v * v * (3 - 2 * v))
        r.step(5)
        height = r.height()
        self.peak = max(self.peak, height)
        self.channels.update(np.flatnonzero(r.d.sensordata > 0))
        if 1000 <= self.i <= 1400:
            self.min_hold = min(self.min_hold, height)
            self.bilateral &= min(r.forces().values()) > 0.05
        return self.i >= self.sequence[-1][0]

    def result(self):
        r = self.r
        off = float(np.linalg.norm(r.d.body("payload").xpos[:2] - [0.594, 0]))
        ok = (
            self.i == 2200
            and self.bilateral
            and self.min_hold > 0.065
            and abs(r.height()) < 0.005
            and off < 0.025
            and not r.contacts()
        )
        return dict(
            success=bool(ok),
            peak_mm=round(1000 * self.peak, 2),
            hold_min_mm=round(self.min_hold * 1000, 2),
            bilateral=bool(self.bilateral),
            release_offset_mm=round(off * 1000, 2),
            touch_channels=len(self.channels),
        )
