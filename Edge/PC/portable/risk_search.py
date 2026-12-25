"""Pair all policies on the same wrist proposals; never read audit outcomes for ranking."""

from range_run import *
from pathlib import Path
import json, math

out = OUT / "risk"
out.mkdir(exist_ok=True)
objects = {
    91: (20, 89),
    92: (25, 108),
    93: (31, 101),
    94: (38, 110),
    95: (47, 115),
    96: (56, 125),
}


def examples():
    samples = []
    for f in sorted(folder.glob("run*.jsonl")) + sorted(folder.glob("confirm*.jsonl")):
        for row in map(json.loads, f.open()):
            if not row.get("o") or not row["o"]["flat"]:
                continue
            seen = set()
            for mode in ["clip", "base", "range", "geo", "safe"]:
                for v in row.get(mode, {}).get("trace", []):
                    key = tuple(v["v"])
                    if key in seen:
                        continue
                    seen.add(key)
                    samples.append(
                        dict(
                            seed=row["seed"],
                            o=row["o"],
                            v=v["v"],
                            reason=v["reason"],
                            passed=v["accept"],
                        )
                    )
    return samples


def risk(o, v, mem):
    # At most one vote per past scene, capped at the 9 nearest.
    best = {}
    for r in mem:
        h = r["o"]
        if family(h)[0] != family(o)[0]:
            continue
        dif = feature(h) - feature(o)
        dv = (np.array(r["v"]) - v) / [18, 6, 9, 10, 7]
        d = float(dif @ dif + dv @ dv)
        if d < 6.25 and d < best.get(r["seed"], (1e9,))[0]:
            best[r["seed"]] = (d, r["reason"])
    near = sorted(best.values())[:9]
    den = bad = good = ik = 0.0
    for d, why in near:
        w = math.exp(-d * 0.65)
        den += w
        if why == "ok":
            good += w
        elif why.startswith("IK"):
            ik += w
        else:
            bad += w
    return dict(
        n=len(near),
        failure=(bad + ik) / (den + 1),
        ik=ik / (den + 1),
        success=good / (den + 1),
    )


def reset(b, pos, seed, arm):
    b.reset(dict(pose=pos))
    b.seed = seed
    b.start[27:34] += np.array(arm)
    b.d.qpos[27:34] = b.start[27:34]
    from sense3 import mj

    mj.mj_forward(b.m, b.d)
    for _ in range(60):
        b.step(b.d, b.start, np.zeros(20))
    b.origin = b.d.xpos[b.obj].copy()
    return detect(b.capture(b.d), seed, 0.255, True)


def pool_for(b, o, mem, seed):
    _, vs = candidates(b, o, [], "clip", seed)
    p = estimate(o, mem)
    if p:
        k = configure(b, o, 0)
        vs.append(physical(b, o, k, np.clip(p["mu"], p["lo"], p["hi"])))
    return vs


def bind(b, o, v):
    b.axis = o["yaw"]
    k = configure(b, o, 0)
    y, a, x, z, s = v
    b.config = (y, a, x / 1000, z / 1000)
    b.shift = s / 1000
    return k


def probe_path(b, o, v):
    k = bind(b, o, v)
    t = time.perf_counter()
    path = b.plan(k, o)
    diag = dict(
        reject=path if isinstance(path, str) else "",
        ms=1000 * (time.perf_counter() - t),
    )
    if isinstance(path, list):
        q = np.array(path[1:])[:, 27:34]
        lo, hi = b.m.jnt_range[b.robot.ids["r"]].T
        diag["margin"] = float(np.min(np.minimum(q - lo, hi - q) / (hi - lo)))
        diag["travel"] = float(np.linalg.norm(q[0] - b.d.qpos[27:34]))
    return path, diag


class OneShot(RepairArm):
    prepared = None

    def plan(self, k, o, offset=0):
        if self.prepared is not None:
            plan = self.prepared
            self.prepared = None
            return plan
        return super().plan(k, o, offset)


def evaluate(b, o, v, path, commit=False):
    bind(b, o, v)
    b.prepared = path
    try:
        return execute(b, o, v, commit)
    finally:
        b.prepared = None


def generate(i):
    sizes.update(objects)
    mem = examples()
    b = OneShot(i)
    try:
        with (out / f"cases{i}.jsonl").open("w") as f:
            for n, c in enumerate([-76, -49, -34, -21, -8, 4, 16, 29, 43, 71]):
                seed = 412000 + 100 * i + n
                rng = np.random.default_rng(seed)
                pos = [
                    n,
                    False,
                    c + int(rng.integers(-4, 5)),
                    *rng.integers(-60, 61, 2).tolist(),
                ]
                arm = rng.uniform(-0.07, 0.07, 7).tolist()
                o = reset(b, pos, seed, arm)
                assert o and o["flat"], (i, n, o)
                row = dict(seed=seed, pos=pos, arm=arm, dim=objects[i], o=o, options=[])
                for v in pool_for(b, o, mem, seed):
                    path, diag = probe_path(b, o, v)
                    z = evaluate(b, o, v, path)
                    if diag["reject"]:
                        assert z["reason"] == diag["reject"]
                    row["options"].append(
                        dict(result=z, check=diag, memory=risk(o, v, mem))
                    )
                print(json.dumps(row), file=f, flush=True)
    finally:
        b.close()
    print("done", i, flush=True)


if __name__ == "__main__":
    (out / "memory.json").write_text(json.dumps(examples()))
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(generate, objects))
