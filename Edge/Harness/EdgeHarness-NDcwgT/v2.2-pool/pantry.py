"""One continuous MuJoCo kitchen scene. No robot transport."""

from marvin import Robot, ET, mj, np
from adaptive import solve_path
from camera import Camera
from copy import deepcopy
from itertools import permutations

NAMES = ("咖啡", "麦片", "茶叶")
COLORS = (".81 .155 .085", ".96 .61 .08", ".055 .52 .395")
SLOTS = (-0.57, -0.19, 0.19, 0.57)
TOP = -0.235
START = (1, 2, 0, None)
ORDER = list(permutations(range(3)))
HOME = 0.255


def vec(v):
    return " ".join(map(str, v))


def shape(parent, kind, pos, size, c, physical=False, **kwargs):
    kw = {} if physical else dict(contype="0", conaffinity="0", mass="0")
    return ET.SubElement(
        parent,
        "geom",
        type=kind,
        pos=vec(pos),
        size=vec(size),
        rgba=c + " 1",
        **kw,
        **kwargs,
    )


def setup(xml, w, table, template, layout):
    w.find("geom[@name='floor']").set("pos", "0 0 -1.16")
    rail = ET.SubElement(w, "body", name="carriage")
    for name, axis, limits in [
        ("track", "0 1 0", "-.74 .74"),
        ("rise", "0 0 1", "-.02 .35"),
    ]:
        ET.SubElement(
            rail,
            "joint",
            name=name,
            type="slide",
            axis=axis,
            range=limits,
            damping="90",
            armature="2",
        )
    for el in list(w):
        if (el.tag == "body" and el not in [table, template, rail]) or el.get(
            "mesh"
        ) == "base_link":
            w.remove(el)
            rail.append(el)
    # Place all robot axes before free joints, matching Robot.step indexing.
    w.remove(template)
    table.find("geom").attrib.update(size=".31 .86 .015", rgba=".79 .64 .47 1")
    for i in range(3):
        b = deepcopy(template)
        b.attrib.update(
            name=f"box{i}", pos=vec([0.594, SLOTS[layout.index(i)], -0.155])
        )
        b.find("freejoint").set("name", f"free{i}")
        b.find("geom").attrib.update(
            name=f"pack{i}", rgba=COLORS[i] + " 1", mass=str([0.16, 0.145, 0.175][i])
        )
        w.append(b)
    for j, y in enumerate(SLOTS):
        c = COLORS[j] if j < 3 else ".26 .34 .42"
        shape(w, "box", (0.594, y, TOP + 0.00025), (0.125, 0.129, 0.0002), c)
        shape(
            w, "box", (0.594, y, TOP + 0.00055), (0.116, 0.120, 0.0001), ".94 .91 .82"
        )
    from pantry_set import decorate

    decorate(xml, w, table, rail, COLORS, shape)


def moves(layout, order=(0, 1, 2)):
    if (
        sorted(x for x in layout if x is not None) != [0, 1, 2]
        or len(layout) != 4
        or tuple(order) not in ORDER
    ):
        raise ValueError("invalid stations")
    work = list(layout)
    targets = list(order) + [None]
    path = []
    while work != targets:
        empty = work.index(None)
        src = (
            work.index(targets[empty])
            if empty < 3
            else next(i for i in range(3) if work[i] != targets[i])
        )
        path.append((work[src], src, empty))
        work[empty], work[src] = work[src], None
    return path


class Kitchen(Robot):
    def __init__(self, layout=START, *, build=setup):
        self.layout = layout
        super().__init__(customize=lambda *a: build(*a, layout))
        self.nominal = self.path.copy()
        self.path = solve_path(self, 0, 0.055)
        self.rail_mass = float(self.m.body_subtreemass[self.m.body("carriage").id]) + 2
        self.clutter = [
            "mug0",
            "mug1",
            "bottle0",
            "bottle1",
            "fruit_dish",
            "cutting_board",
        ]
        self.cargo = [self.m.geom(f"pack{i}").id for i in range(3)]
        self.reset()

    def reset(self):
        super().reset()
        self.goal = np.array([0.0, HOME])
        self.d.qpos[:2] = self.goal
        mj.mj_forward(self.m, self.d)

    def drive(self):
        self.d.qfrc_applied[:2] = self.d.qfrc_bias[:2] + self.rail_mass * (
            2400 * (self.goal - self.d.qpos[:2]) - 95 * self.d.qvel[:2]
        )
        self.step(5)

    def xyz(self, i):
        return self.d.body(f"box{i}").xpos.copy()

    def touch(self, i):
        a = set()
        for c in self.d.contact:
            if self.cargo[i] in c.geom:
                other = next(k for k in c.geom if k != self.cargo[i])
                name = self.m.body(self.m.geom_bodyid[other]).name
                if name.startswith(("l_", "r_")):
                    a.add(name[0])
        return a


class Move:
    def __init__(self, r, job):
        self.r = r
        self.item, self.src, self.dst = job
        s, t = SLOTS[self.src], SLOTS[self.dst]
        self.phases = [
            (0, 0, *r.goal, "定位"),
            (245, 0, s, HOME, "滑台定位"),
            (480, 0, s, 0.0, "下降"),
            (780, 20, s, 0.0, "双手合拢"),
            (870, 20, s, 0.0, "夹持"),
            (1080, 42, s, 0.19, "抬升"),
            (1560, 42, t, 0.19, "越障搬运"),
            (1790, 20, t, 0.0, "下放"),
            (2070, 0, t, 0.0, "松开"),
            (2290, 0, t, HOME, "撤回"),
            (2400, 0, t, HOME, "复核"),
        ]
        self.peak = 0.0
        self.min_z = 10.0
        self.drift = 0.0
        self.both = True
        self.refs = np.array([r.d.body(n).xpos.copy() for n in r.clutter])
        self.cid = [r.m.body(n).id for n in r.clutter]
        self.incidental = 0.0
        self.initial = [r.xyz(i) for i in range(3)]
        self.i = 0
        self.phase = "定位"

    def tick(self):
        self.i += 1
        r = self.r
        for prev, nex in zip(self.phases, self.phases[1:]):
            if self.i <= nex[0]:
                break
        a, k, y, z, _ = prev
        b, l, v, w, self.phase = nex
        p = (self.i - a) / (b - a)
        p = p * p * (3 - 2 * p)
        r.waypoint(k + p * (l - k))
        r.goal[:] = [y + p * (v - y), z + p * (w - z)]
        r.drive()
        xyz = r.xyz(self.item)
        self.peak = max(self.peak, xyz[2] + 0.155)
        if 1080 <= self.i <= 1560:
            self.min_z = min(self.min_z, xyz[2] + 0.155)
            self.both &= len(r.touch(self.item)) == 2
        self.incidental = max(
            self.incidental,
            np.linalg.norm(r.d.xpos[self.cid] - self.refs, axis=1).max(),
        )
        for j in range(3):
            if j != self.item:
                self.drift = max(self.drift, np.linalg.norm(r.xyz(j) - self.initial[j]))

    def result(self):
        xyz = self.r.xyz(self.item)
        off = np.linalg.norm(xyz[:2] - [0.594, SLOTS[self.dst]])
        release = not self.r.touch(self.item)
        ok = (
            self.i == 2400
            and self.both
            and self.min_z > 0.18
            and off < 0.025
            and abs(xyz[2] + 0.155) < 0.005
            and self.drift < 0.005
            and self.incidental < 0.005
            and release
        )
        return dict(
            ok=bool(ok),
            clutter_mm=round(float(self.incidental * 1000), 3),
            item=self.item,
            src=self.src,
            dst=self.dst,
            peak_mm=round(float(self.peak * 1000), 2),
            carry_mm=round(float(self.min_z * 1000), 2),
            both=self.both,
            release=release,
            error_mm=round(float(off * 1000), 2),
            drift_mm=round(float(self.drift * 1000), 3),
        )
