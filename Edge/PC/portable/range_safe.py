from range_run import *

new = {
    81: (22, 88),
    82: (26, 104),
    83: (34, 102),
    84: (46, 108),
    85: (52, 119),
    86: (57, 121),
}


def plan_set(b, o, mem, mode, seed):
    _, seq = candidates(b, o, [], "clip", seed)
    if not o["flat"] or mode == "clip":
        return None, seq, None
    p = estimate(o, mem) if mode == "safe" else None
    # Reverse direction is retained unless the same IK/path check rejects it.
    j = 2 if abs(o["yaw"]) <= 45 else 1
    y, a, x, z, s = seq[j]
    k = configure(b, o, 1)
    b.config = (y, a, x / 1000, z / 1000)
    b.shift = 0
    b.axis = o["yaw"]
    rev = b.plan(k, o)
    if not isinstance(rev, str):
        return p, seq, "reachable"
    del seq[j]
    if p:
        v = physical(b, o, k, np.clip(p["mu"], p["lo"], p["hi"]))
        lead = abs(o["yaw"]) > 45 or (p["confidence"] >= 0.6 and abs(o["yaw"]) > 19)
        # Retain the analytic first choice when confidence is low.
        seq.insert(0 if lead else 1, v)
    else:
        # Geometry-only comparison, promote the built-in reach repair.
        j = 2 if abs(o["yaw"]) <= 45 else 1
        seq.insert(0 if abs(o["yaw"]) > 45 else 1, seq.pop(j))
    return p, seq, rev


def guarded_search(b, o, mem, mode, seed, cache=None):
    t = time.perf_counter()
    p, vs, check = plan_set(b, o, mem, mode, seed)
    prep = 1000 * (time.perf_counter() - t)
    trace = []
    for v in vs:
        key = None if v is None else tuple(v)
        if cache is not None and key in cache:
            z = cache[key]
        else:
            z = execute(b, o, v)
            if cache is not None:
                cache[key] = z
        trace.append(z)
        if z["accept"] or z["reason"] == "target_changed":
            break
    return dict(prior=p, trace=trace, prep=prep, reverse_check=check)


def worker2(i):
    sizes.update(new)
    b = RepairArm(i)
    mem = history()
    try:
        with (folder / f"confirm{i}.jsonl").open("w") as f:
            for n, c in enumerate([-69, -34, -16, -2, 13, 25, 39, 73]):
                seed = 186040 + i * 100 + n
                rng = np.random.default_rng(seed)
                pos = [
                    n,
                    False,
                    c + int(rng.integers(-5, 6)),
                    *rng.integers(-54, 55, 2).tolist(),
                ]
                o = observe(b, pos, seed)
                assert o and o["flat"]
                row = dict(seed=seed, pos=pos, dim=new[i], o=o)
                cache = {}
                for mode in ("clip", "geo", "safe"):
                    row[mode] = guarded_search(b, o, mem, mode, seed, cache)
                row["distinct"] = len(cache)
                z = row["safe"]["trace"][-1]
                if z["accept"]:
                    row["commit"] = execute(b, o, z["v"], True)
                print(json.dumps(row), file=f, flush=True)
    finally:
        b.close()
    print(i, flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(worker2, new))
