"""Simulator adapter for the existing A/B grasp contract."""

from whole_v2 import Bench, fingers, np, copy
from motion.runtime import Runtime, Request, Reject, OrderedDict


class Carry(Runtime):
    stages = ("approach", "descend", "close", "lift", "carry", "hold")

    def __init__(self, bench, k, obs, pause=False):
        self.b = bench
        self.k = k
        self.obs = obs
        self.pause = pause
        self.a = bench.robot
        self.m = bench.m
        self.dt = self.m.opt.timestep
        self.cache = OrderedDict()
        self.revision = 0
        self.hits = 0
        self.timings = []
        self.d = copy.copy(bench.d)
        self.command = bench.start.copy()
        self.skills = {n: self.plan for n in self.stages}
        self.macros = {"transport": self.expand_move}
        self.history = []
        self.holding = []
        self.corrections = []

    def expand_move(self, r):
        return [
            Request(
                n if i < 5 else r.id,
                n,
                "r",
                (),
                deps=(self.stages[i - 1],) if i else r.deps,
                resources=("right_hand", "object"),
            )
            for i, n in enumerate(self.stages)
        ]

    def plan(self, r, start):
        self.stage = r.skill
        if r.skill == "approach":
            self.path = self.b.plan(self.k, self.obs)
            if isinstance(self.path, str):
                raise Reject(self.path)
        if r.skill == "descend":
            new = self.b.observe(self.d)
            if new:
                shift = np.subtract(new["xyz"][:2], self.obs["xyz"][:2])
                if 0.001 <= np.linalg.norm(shift) <= 0.012:
                    adj = dict(self.obs, xyz=new["xyz"][:2] + [self.obs["xyz"][2]])
                    alt = self.b.plan(self.k, adj)
                    if not isinstance(alt, str) and not self.a.check(
                        self.a.path(self.path[1], alt[2])
                    ):
                        self.path[2:] = alt[2:]
                        self.corrections.append(shift.tolist())
        a, b, n = [
            (0, 1, 950),
            (1, 11, 620),
            (11, 11, 600),
            (11, 21, 600),
            (21, 31, 650),
            (31, 31, 210),
        ][self.stages.index(r.skill)]
        t = np.arange(1, n + 1) / n
        if self.pause and r.skill == "carry":
            # Smoothly slow the trajectory clock then ramp it back up, no change of grip.
            u = np.arange(1, 121) / 120
            slow = 120 * (u - u**3 + 0.5 * u**4)
            t = (
                np.r_[
                    np.arange(1, 251),
                    250 + slow,
                    np.full(300, 310),
                    370 - np.r_[slow[-2::-1], 0],
                    np.arange(371, 651),
                ]
                / 650
            )
            t[-1] = 1
        s = t * t * (3 - 2 * t)
        h = a + s * (b - a)
        j = h.astype(int)
        alpha = (h - j)[:, None]
        p = np.array(self.path)
        q = p[j] * (1 - alpha) + p[np.minimum(j + 1, b)] * alpha
        grip = fingers(None if r.skill in ("approach", "descend") else self.k)
        q[:, 34:54] = start[34:54] + s[:, None] * (grip - start[34:54])
        return q

    def compose(self, paths):
        assert len(paths) == 1
        return paths[0]

    def step(self, d, q):
        self.b.step(d, q, q[34:54])
        if d.warning.number.any():
            raise Reject("unstable")
        if d is not self.d or round(d.time * 1000) % 5:
            return
        touch = set()
        for pair in self.a.contacts(d):
            if "object" not in pair:
                raise Reject("collision:" + str(pair))
            for v in pair:
                if v.startswith("r_"):
                    touch.add(v.split("_")[1])
        grip = "tf" in touch and bool(touch & {"if", "mf", "rf", "lf"})
        z = (d.xpos[self.b.obj, 2] - self.b.origin[2]) * 1000
        self.history.append((self.stage, bool(grip), float(z)))
        if (
            self.stage == "carry"
            and self.pause
            and 370 < len(self.history) * 5 - 2770 <= 670
        ):
            self.holding.append(bool(grip and 90 <= z <= 110))
            if len(self.holding) >= 3 and not any(self.holding[-3:]):
                self.invalidate()
                raise Reject("lost_hold")

    def preview(self, path):
        # Full transaction is sandboxed on a copy until the verifier accepts.
        if not np.isfinite(path).all():
            raise Reject("invalid trajectory")

    def tracking_error(self):
        if self.stage == "close" and not self.history[-1][1]:
            raise Reject("miss")
        if self.stage == "lift" and not (
            self.history[-1][1] and 90 <= self.history[-1][2] <= 110
        ):
            raise Reject("lift")
        return np.max(abs(self.d.qpos[27:34] - self.command[27:34]))

    def execute(self, commit=False):
        why = "ok"
        try:
            x = self.run([Request("transport", "transport", "r", ())])
            why = next((v for v in x["status"].values() if v != "done"), "ok")
        except Reject as err:
            why = str(err)
        delta = (self.d.xpos[self.b.obj] - self.b.origin) * 1000
        if why == "ok" and (
            np.linalg.norm(delta[:2] - [100, 0]) > 15
            or sum(g and 90 <= z <= 110 for _, g, z in self.history[-42:]) < 40
        ):
            why = "drift"
        if commit:
            self.b.d = self.d
        return dict(
            ok=why == "ok",
            why=why,
            delta=delta.round(3).tolist(),
            events=self.events,
            held=sum(self.holding),
            samples=len(self.holding),
            corrections=self.corrections,
            sim_ms=len(self.timings),
        )


class Integrated(Bench):
    def run(self, k, obs, preview, offset=0, extended=False):
        return Carry(self, k, obs).execute(commit=not preview)
