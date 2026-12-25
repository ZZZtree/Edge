"""Matched clutter trials on Marvin. One randomized action per scene."""

from crowded_world import *
from angle_rsi import suggest, read
from cup_trial import trial
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
import traceback

CAT.update({102: ("红色圆柱", 34, 99, "#fa4d39"), 106: ("青色短罐", 41, 72, "#22c7e5")})
for i, (_, w, h, _) in CAT.items():
    sizes[i] = (w, h)
IDS = list(CAT)
ACTIONS = ["抬升", "右移", "入盒", "上盘"]


def sample(n):
    rng = np.random.default_rng(41000 + n)
    j = lambda u: int(rng.integers(-u, u + 1))
    seq = np.random.default_rng(41000 + n // 27).permutation(
        [(i, a) for i in IDS for a in ACTIONS] + [(105, "立放")] * 3
    )
    i, action = seq[n % 27]
    i = int(i)
    action = str(action)
    bins = {
        "盘": [108 + j(7), 95 + j(6), 70, 79, 5],
        "盒": [107 + j(7), -96 + j(6), 74, 80, 30],
    }

    def bounds(z, a):
        _, w, h, _ = CAT[z]
        c, s = np.abs([np.cos(np.deg2rad(a)), np.sin(np.deg2rad(a))])
        return np.array([c * w + s * h, s * w + c * h]) / 2

    for _ in range(60):
        objects = {}
        used = []
        for z in [i] + sorted([x for x in IDS if x != i], key=lambda x: -CAT[x][2]):
            for _ in range(450):
                a = j(65) if z != i else j([20, 45, 70][n % 3])
                x, y = (-69 + j(52), j(112)) if z == i else (-100 + j(113), j(222))
                e = bounds(z, a)
                p = np.array([x, y])
                if x + e[0] > 17 or x - e[0] < -221 or abs(y) + e[1] > 244:
                    continue
                if any(np.all(abs(p - q) < e + f + 10) for q, f in used):
                    continue
                used.append((p, e))
                objects[z] = [x, y, a]
                break
            else:
                break
        if len(objects) == len(IDS):
            return objects, bins, i, action
    raise ValueError(n)


@lru_cache(None)
def memory():
    return read("pool")


def options(b, o, k, action, policy):
    y = o["yaw"]
    base = np.clip(y if abs(y) >= 7 else 0, -8, 19)
    carry = action == "右移"
    if policy in ("union", "extra"):
        prior = options(b, o, k, action, "base")
        more = [v for v in options(b, o, k, action, "new") if v not in prior]
        return prior + more if policy == "union" else more
    old = (
        [[0, 0, 0, 0, -3, -2], [0, 0, 0, 0, 0, -2], [0] * 6]
        if k == "B"
        else [[-30, -30, 0, y - 10 - base, 0, 0], [0] * 6, [0, 0, 0, 0, 0, -2]]
    )
    if policy == "base":
        return [
            (v, bool(v[0]))
            for v in dict.fromkeys(
                map(tuple, old + list(candidates(b, o, k, False, 4)))
            )
        ]
    pool = [
        ([0] * 6, False),
        ([0, 0, 0, 0, 0, -2], False),
        ([0, 0, 0, y - base, 0, 0], True),
    ]
    if k == "B":
        pool.insert(0, (old[0], False))
    else:
        pool.insert(0, (old[0], True))
    for _, _, _, v in suggest(o, memory()):
        pool.append((list(v), bool(v[0])))
    pool.extend((v, True) for v in candidates(b, o, k, carry, 5))
    if abs(y) > 35:
        pool = pool[6:8] + pool[:6] + pool[8:]
    return list(dict.fromkeys((tuple(v), e) for v, e in pool))[:7]


def run_one(b, action, policy, record=None, log=lambda x: None):
    t = time.monotonic()
    initial = b.d
    others = initial.xpos[b.other].copy()
    result = dict(
        ok=False, trace=[], grasp=False, peak_mm=0, final_mm=0, stage="vision"
    )
    try:
        frames=b.capture(initial)
        o = detect(frames, b.seed, 0.255, True)
        if not o or not o["flat"]:
            return result
        if getattr(b,"refine",None):
            o=b.refine(frames,o)
        if getattr(b,"remember",False):
            b.anchor=o["xyz"]
            b.track=(initial.time,b.anchor)
        result["obs"] = o
        k = configure(b, o, 2)
        result["hand"] = k
        b.carry_requested = action == "右移"

        def save(stage, d):
            if stage == "reset":
                result["peak_mm"] = 0
            elif b.other:
                result["peak_mm"] = max(
                    result["peak_mm"],
                    float(
                        np.max(np.linalg.norm(d.xpos[b.other] - others, axis=1)) * 1000
                    ),
                )
            if record:
                record(stage, d)

        class Watch(Servo):
            def step(self, d, q):
                super().step(d, q)
                if len(self.timings) % 33 == 0:
                    save(self.stage, d)

        result["stage"] = "grasp"
        for v, elbow in options(b, o, k, action, policy):
            b.d = initial
            if getattr(b,"remember",False):b.track=(initial.time,b.anchor)
            b.elbow_search = elbow
            save("reset", initial)
            r = attempt(b, o, v, True, hand=k, carry=b.carry_requested, servo=Watch)
            row = dict(
                param=list(v),
                elbow=elbow,
                reason=r["reason"],
                audit=bool(r["audit_ok"]),
                delta=r["delta"],
                post=[],
            )
            result["trace"].append(row)
            log(
                f"候选 {len(result['trace'])} · "
                + (
                    r["reason"]
                    if r["reason"] != "ok" or r["audit_ok"]
                    else "audit_failed"
                )
            )
            if not (r["accept"] and r["audit_ok"]):
                continue
            result["grasp"] = True
            result["stage"] = "placement"
            save("held", b.d)
            for param in (
                [-45, -30, 0, 20]
                if action == "立放"
                else ([75, 62] if k == "B" else [20, 40])
            ):
                save("retry", b.d)
                if action in ACTIONS[:2]:
                    status, d = "ok", b.d
                elif action == "立放":
                    x, y = b.bins["盘"][:2]
                    src = b.objects[b.i]
                    ret = trial(
                        b, 1, param, (x - src[0]) / 1000, save, (y - src[1] - 2) / 1000
                    )
                    if isinstance(ret, str):
                        row["post"].append(ret)
                        continue
                    status, d = ret
                else:
                    status, d = transfer(
                        b, "盒" if action == "入盒" else "盘", 0, save, param
                    )
                row["post"].append(status)
                if status != "ok":
                    continue
                drift = (
                    float(
                        np.max(np.linalg.norm(d.xpos[b.other] - others, axis=1)) * 1000
                    )
                    if b.other
                    else 0.0
                )
                result["final_mm"] = drift
                if max(drift, result["peak_mm"]) > 5:
                    row["post"].append("neighbor_displaced")
                    continue
                result.update(
                    ok=True,
                    stage="done",
                    end=((d.xpos[b.obj] - T) * 1000).round(2).tolist(),
                )
                save("end", d)
                return result
        return result
    finally:
        b.d = initial
        result["sec"] = round(time.monotonic() - t, 3)


def benchmark(n):
    objects, bins, i, a = sample(n)
    rec = dict(seed=n, objects=objects, bins=bins, target=i, action=a)
    for label, items in [("dense", objects), ("solo", {i: objects[i]})]:
        b = World(items, bins, i)
        try:
            runs = ["base", "new"] if label == "dense" else ["new"]
            if n % 2:
                runs.reverse()
            for p in runs:
                rec[label + "_" + p] = run_one(b, a, p)
        finally:
            b.close()
    return rec


if __name__ == "__main__":
    with ProcessPoolExecutor(int(sys.argv[1])) as pool:
        for row in pool.map(benchmark, range(int(sys.argv[2]), int(sys.argv[3]))):
            print(json.dumps(row, ensure_ascii=False, default=float), flush=True)
