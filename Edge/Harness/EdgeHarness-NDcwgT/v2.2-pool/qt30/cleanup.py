"""Continuous cluttered kitchen, with a passive drawer and three free bodies."""

from adaptive import solve_path
from pantry import Kitchen, Move, HOME, TOP, NAMES, shape, setup, vec, ET, np, mj
import random, math

PICK = (-0.43, -0.042, 0.345)
BINS = (-1.24, -0.84, 1.05)
HOME = 0.324
PULL = 0.49
GRIP = 0.68
LEVEL = 0.034
SHAPES = ("圆罐", "纸盒", "八角罐")


def spec(seed):
    g = random.Random(seed)
    order = [0, 1, 2]
    g.shuffle(order)
    return dict(
        seed=seed,
        layout=order + [None],
        positions=[
            (
                0.594 + g.uniform(-0.007, 0.007),
                PICK[order.index(i)] + g.uniform(-0.022, 0.022),
            )
            for i in range(3)
        ],
        occlude=g.randrange(3),
        mu=g.uniform(0.78, 1.12),
    )


def build(xml, w, table, template, cfg):
    setup(xml, w, table, template, cfg["layout"])
    rail = w.find("body[@name='carriage']")
    rail.find("joint[@name='track']").set("range", "-1.49 1.49")
    table.find("geom").set("size", ".31 1.96 .015")
    for el in list(w.findall("geom")):
        if not el.get("pos"):
            continue
        x, y, z = map(float, el.get("pos").split())
        if abs(x - 0.594) < 0.001 or abs(x - 0.753) < 0.001:
            w.remove(el)
        elif z < -1.1 and abs(x) < 0.2:
            el.set("size", ".025 1.77 .04")
    for sign in [-1, 1]:
        shape(w, "box", (0.69, sign * 1.40, -0.74), (0.288, 0.559, 0.46), ".21 .35 .36")
        for k in range(3):
            y = sign * (1.03 + 0.37 * k)
            shape(w, "box", (0.982, y, -0.627), (0.01, 0.18, 0.327), ".31 .49 .47")
            shape(w, "box", (0.999, y, -0.35), (0.008, 0.06, 0.007), ".93 .66 .26")
    for i, (x, y) in enumerate(cfg["positions"]):
        b = w.find(f"body[@name='box{i}']")
        b.set("pos", vec([x, y, -0.155]))
        g = b.find("geom")
        g.set("friction", f"{cfg['mu']} .005 .0001")
        if i != 1:
            for extra in b.findall("geom")[1:]:
                b.remove(extra)
            if i == 0:
                g.attrib.update(type="cylinder", size=".081 .080")
                for z, c, h in [
                    (0.075, ".31 .14 .08", 0.007),
                    (-0.012, ".94 .7 .39", 0.017),
                ]:
                    shape(b, "cylinder", (0, 0, z), (0.082, h), c)
            else:
                xy = [
                    (0.095, 0.048),
                    (0.063, 0.08),
                    (-0.063, 0.08),
                    (-0.095, 0.048),
                    (-0.095, -0.048),
                    (-0.063, -0.08),
                    (0.063, -0.08),
                    (0.095, -0.048),
                ]
                ET.SubElement(
                    xml.find("asset"),
                    "mesh",
                    name="octagon",
                    vertex=vec([v for z in [-0.08, 0.08] for p in xy for v in (*p, z)]),
                )
                del g.attrib["size"]
                g.attrib.update(type="mesh", mesh="octagon")
                shape(b, "box", (0.0955, 0, 0), (0.001, 0.035, 0.045), ".92 .85 .58")
                shape(
                    b,
                    "ellipsoid",
                    (0.097, 0, 0),
                    (0.001, 0.016, 0.028),
                    ".05 .4 .21",
                    euler="-.55 0 0",
                )
        # Colored fiducials are visible to the overview and top-down cameras.
        color = ["1 .01 .88", ".01 .96 1", ".37 .01 1"][i]
        shape(b, "box", (0, 0, 0.09), (0.029, 0.034, 0.001), color)
    # An upright menu board blocks the front camera at one random pickup.
    y = cfg["positions"][cfg["occlude"]][1] * 0.90
    menu = ET.SubElement(w, "body", name="menu", pos=f".79 {y} -.235")
    shape(
        menu, "box", (0, 0, 0.17), (0.012, 0.115, 0.17), ".115 .24 .255", physical=True
    )
    for h, width in [(0.292, 0.082), (0.251, 0.06), (0.211, 0.077), (0.17, 0.053)]:
        shape(menu, "box", (0.013, 0, h), (0.002, width, 0.005), ".95 .82 .53")
    for j in range(2):
        y = BINS[j]
        shape(w, "box", (0.594, y, TOP + 0.001), (0.133, 0.168, 0.0005), ".24 .58 .67")
        for side in [-1, 1]:
            shape(
                w,
                "box",
                (0.594 + side * 0.131, y, TOP + 0.011),
                (0.004, 0.165, 0.011),
                ".15 .41 .52",
                physical=True,
            )
    # Open-front housing and a sliding tray; no actuator on this joint.
    for s in [-1, 1]:
        shape(
            w,
            "box",
            (0.594 + s * 0.173, 1.72, -0.10),
            (0.009, 0.28, 0.135),
            ".18 .34 .35",
            physical=True,
        )
    shape(
        w,
        "box",
        (0.594, 1.72, 0.039),
        (0.183, 0.28, 0.009),
        ".67 .44 .27",
        physical=True,
    )
    d = ET.SubElement(w, "body", name="drawer", pos=vec([0.594, BINS[2] + PULL, TOP]))
    ET.SubElement(
        d,
        "joint",
        name="drawer_slide",
        type="slide",
        axis="0 -1 0",
        range="0 .5",
        damping="3",
        frictionloss="1.2",
    )

    def part(p, s, c, m, **kw):
        shape(d, "box", p, s, c, physical=True, mass=str(m), **kw)

    part((0, 0, 0.024), (0.152, 0.227, 0.010), ".84 .60 .31", 0.36)
    for s in [-1, 1]:
        part((s * 0.15, 0, 0.043), (0.004, 0.228, 0.02), ".55 .31 .16", 0.05)
        part((0, s * 0.224, 0.045), (0.15, 0.006, 0.021), ".53 .28 .14", 0.06)
    part((0, -0.307, 0.04), (0.026, 0.088, 0.016), ".45 .28 .14", 0.04)
    part((0, -0.37, 0.083), (0.024, 0.024, 0.043), ".57 .4 .23", 0.04)
    part((0, -0.37, 0.188), (0.095, 0.080, 0.08), ".81 .49 .14", 0.12, name="handle")
    shape(d, "box", (0.096, -0.37, 0.188), (0.002, 0.047, 0.015), ".29 .16 .08")


class Room(Kitchen):
    def __init__(self, cfg):
        super().__init__(cfg, build=build)
        self.goal[1] = HOME
        self.cfg = cfg
        self.default_path = self.path
        self.tea_path = (
            solve_path(self, 0, 0.055, reach=0.055)
            if not cfg.get("uniform", False)
            else self.path
        )
        self.cargo.append(self.m.geom("handle").id)
        for _ in range(60):
            self.drive()

    @property
    def opening(self):
        return float(self.d.joint("drawer_slide").qpos[0])

    def xyz(self, i):
        if i == 3:
            return self.d.geom("handle").xpos.copy()
        return super().xyz(i)


class Pull:
    def __init__(self, r):
        s = GRIP + PULL
        self.r = r
        self.i = self.contacts = 0
        self.both = 0
        self.motion = 0
        self.phases = [
            (0, 0, *r.goal, "就位"),
            (420, 0, s, HOME, "定位抽屉"),
            (630, 0, s, 0.108, "下降"),
            (920, 20, s, 0.108, "夹住把手"),
            (1100, 20, s, 0.108, "确认接触"),
            (1600, 20, GRIP, 0.108, "拉开抽屉"),
            (1750, 20, GRIP, 0.108, "停稳"),
            (2000, 0, GRIP, 0.108, "松开"),
            (2290, 0, GRIP, HOME, "撤回"),
            (2400, 0, GRIP, HOME, "检查开度"),
        ]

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
        old = r.opening
        r.drive()
        if 1100 <= self.i <= 1600:
            contact = r.touch(3)
            self.both += int(len(contact) == 2)
            if contact:
                self.motion += r.opening - old

    def result(self):
        return dict(
            ok=bool(
                abs(self.r.opening - PULL) < 0.017
                and self.motion > 0.42
                and not self.r.touch(3)
            ),
            opening=round(self.r.opening * 1000, 2),
            contact_motion=round(self.motion * 1000, 2),
            both_steps=self.both,
        )


class Carry(Move):
    def __init__(self, r, item, y, dst):
        super().__init__(r, (item, 0, 1))
        r.path = r.tea_path if item == 2 else r.default_path
        self.src = y
        self.dst = dst
        self.to = destination(r, dst)
        self.level = LEVEL if dst == 2 else 0
        self.source_level = LEVEL if y > 0.85 else 0
        for k, (end, l, v, w, phase) in enumerate(self.phases):
            if not k:
                continue
            self.phases[k] = (
                end,
                l,
                y if k < 6 else self.to,
                (
                    0.265
                    if k in (5, 6)
                    else (
                        self.level
                        if k in (7, 8)
                        else self.source_level if k in (2, 3, 4) else w
                    )
                ),
                phase,
            )

    def redirect(self, dst):
        if self.i >= 1080:
            raise RuntimeError("已经开始横移")
        self.dst = dst
        self.to = destination(self.r, dst)
        self.level = LEVEL if dst == 2 else 0
        for k in range(6, len(self.phases)):
            end, l, v, w, phase = self.phases[k]
            self.phases[k] = (end, l, self.to, self.level if k in (7, 8) else w, phase)

    def result(self):
        x, y, z = self.r.xyz(self.item)
        err = math.hypot(x - 0.594, y - self.to)
        ok = (
            self.both
            and self.min_z > 0.215
            and err < 0.028
            and abs(z + 0.155 - self.level) < 0.009
            and not self.r.touch(self.item)
            and self.incidental < 0.008
            and self.drift < 0.008
        )
        return dict(
            item=self.item,
            dst=self.dst,
            ok=bool(ok),
            both=self.both,
            err=round(err * 1000, 2),
            min_height=round(float(self.min_z * 1000), 2),
            xyz=np.round([x, y, z], 4).tolist(),
            drift=round(float(self.drift * 1000), 2),
        )


def destination(r, dst):
    if dst == 2:
        if abs(r.opening - PULL) > 0.017:
            raise ValueError("抽屉开度不足")
        return BINS[2] + PULL - r.opening
    return (*BINS, *PICK)[dst]


def station(y):
    sites = (*BINS, *PICK)
    j = min(range(len(sites)), key=lambda k: abs(sites[k] - y))
    if abs(y - sites[j]) > 0.075:
        raise ValueError("物品不在已标定操作区")
    return j


def plan(obs, drawer):
    if set(obs) != {0, 1, 2}:
        raise ValueError("复查未找到全部目标，停止运动")
    pos = {i: station(v[1]) for i, v in obs.items()}
    if len(set(pos.values())) != 3:
        raise ValueError("检测到重叠目标")
    work = []
    while True:
        free = [j for j in range(6) if j not in pos.values()]
        wrong = next((i for i in pos if i != drawer and pos[i] == 2), None)
        candidates = sorted([i for i in pos if pos[i] >= 3], key=lambda i: pos[i])
        if wrong is not None:
            item = wrong
            dst = free[0]
        elif pos[drawer] < 2:
            item = drawer
            dst = 2
        elif candidates:
            item = candidates[0]
            dst = 2 if item == drawer else free[0]
        else:
            break
        if dst not in free or len(work) >= 6:
            raise RuntimeError("没有可执行的空位计划")
        work.append((item, dst))
        pos[item] = dst
    return work
