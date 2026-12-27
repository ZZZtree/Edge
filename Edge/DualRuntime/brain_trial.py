"""Paired counterfactuals on identical initial states. Only score() can access contact labels."""

from sense3 import *
from motion.carry import Carry, Request, Reject
from motion.runtime import Runtime
import json, sys
from pathlib import Path

OUT = Path("results/brain3")
OUT.mkdir(exist_ok=True)
SK = dict(
    P="approach", D="descend", A="close", B="close", L="lift", X="carry", H="hold"
)


def valid(code):
    return code in ("PDALXH", "PDBLXH", "PDALH", "PDBLH", "S", "I", "N")


def score(b, d, origin):
    touch = set()
    bad = False
    for pair in b.robot.contacts(d):
        if "object" not in pair:
            bad = True
        for v in pair:
            if v.startswith("r_"):
                touch.add(v.split("_")[1])
    return (
        bool("tf" in touch and touch & {"if", "mf", "rf", "lf"}),
        bad,
        ((d.xpos[b.obj] - origin) * 1000).tolist(),
    )


class AuditWindow:
    """Only for the preview lane. Keep all-time collision evidence outside the tail."""
    def __init__(self):
        from collections import deque
        self.tail = deque(maxlen=42)
        self.forbidden = False
        self.samples = 0

    def append(self, row):
        self.samples += 1
        self.forbidden |= bool(row[1])
        self.tail.append(row)

    def summary(self):
        return self.forbidden, self.tail


class Program(Carry):
    def __init__(self, b, obs, code):
        if not valid(code) or len(code) < 5:
            raise Reject("invalid program")
        super().__init__(b, code[2], obs)
        self.code = code
        self.audit = AuditWindow() if getattr(self, "stream_audit", False) else []
        self.vis = []

    def plan(self, r, start):
        if r.skill == "hold" and "X" not in self.code:
            self.stage = r.skill
            return np.tile(start, (210, 1))
        return super().plan(r, start)

    def step(self, d, q):
        self.b.step(d, q, q[34:54])
        if d.warning.number.any():
            raise Reject("unstable")
        if len(self.timings) % 5 == 0:
            self.audit.append(score(self.b, d, self.b.origin))

    def tracking_error(self):
        if self.stage in ["lift", "hold"]:
            self.vis.append(self.b.observe(self.d))
        return np.max(abs(self.d.qpos[27:34] - self.command[27:34]))

    def test(self, commit=False):
        t = now()
        reason = "ok"
        nodes = [
            Request(SK[c], SK[c], "r", (), deps=(SK[self.code[i - 1]],) if i else ())
            for i, c in enumerate(self.code)
        ]
        try:
            x = self.run(nodes)
            reason = next((v for v in x["status"].values() if v != "done"), "ok")
        except Reject as e:
            reason = str(e)
        if commit:
            self.b.d = self.d
        target = 100 if "X" in self.code else 0
        if reason == "ok":
            for obs, dx in zip(self.vis, [0, target]):
                if not obs:
                    reason = "lost_visual"
                    break
                err = np.subtract(obs["xyz"], self.obs["xyz"]) * 1000 - [dx, 0, 100]
                if abs(err[2]) > 15 or np.linalg.norm(err[:2]) > 18:
                    reason = "visual_drift"
                    break
        if isinstance(self.audit, AuditWindow):
            forbidden, tail = self.audit.summary()
        else:
            forbidden, tail = any(z[1] for z in self.audit), self.audit[-42:]
        final = tail[-1][-1] if tail else [0, 0, 0]
        truth = bool(
            len(self.vis) == 2
            and not forbidden
            and sum(g and 90 <= p[2] <= 110 for g, _, p in tail) >= 40
            and np.linalg.norm(np.subtract(final[:2], [target, 0])) <= 15
        )
        return dict(
            code=self.code,
            reason=reason,
            accept=reason == "ok",
            audit_ok=truth,
            delta=final,
            obs=self.vis,
            ms=round(1000 * (now() - t), 2),
            sim=len(self.timings),
            events=self.events,
        )


def pose(i, n):
    rng = np.random.default_rng(7311 + n * 73 + i)
    return [
        n,
        n % 5 != 4,
        int(rng.integers(-42, 43)),
        *rng.integers(-17, 18, 2).tolist(),
    ]


def trial(b, i, n):
    p = pose(i, n)
    b.reset(dict(pose=p))
    b.seed = n * 100 + i
    t = now()
    frames = b.capture(b.d)
    m = now()
    o = detect(frames, b.seed)
    end = now()
    record = dict(
        i=i,
        n=n,
        pose=p,
        obs=o,
        capture=(m - t) * 1000,
        detect=(end - m) * 1000,
        options={},
    )
    if o:
        record["err"] = float(np.linalg.norm(b.origin - o["xyz"]) * 1000)
        for k in "AB":
            record["options"][k] = Program(b, o, "PD" + k + "LXH").test()
    if n == 0:
        cv2.imwrite(
            str(OUT / f"scene{i}.jpg"), np.hstack([r[0] for r in frames])[:, :, ::-1]
        )
    return record


if __name__ == "__main__":
    f = OUT / "filtered.jsonl"
    done = (
        {(r["i"], r["n"]) for r in map(json.loads, f.open())} if f.exists() else set()
    )
    with f.open("a") as out:
        for i in (1, 3, 20, 21, 14, 17, 4, 13, 5, 16):
            b = RGBBench(i)
            try:
                for n in range(10):
                    if (i, n) in done:
                        continue
                    r = trial(b, i, n)
                    print(json.dumps(r), file=out, flush=True)
                    print(
                        i,
                        n,
                        round(r.get("err", -1), 2),
                        [
                            (k, u["reason"], u["audit_ok"])
                            for k, u in r["options"].items()
                        ],
                        flush=True,
                    )
            finally:
                b.close()
