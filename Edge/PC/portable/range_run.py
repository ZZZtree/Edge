from range_prior import *

dims = {
    71: (21, 83),
    72: (27, 94),
    73: (36, 103),
    74: (43, 117),
    75: (53, 116),
    76: (58, 129),
}


def execute(b, o, v, commit=False, hand=None, *, carry=True, servo=None):
    b.axis = o["yaw"]
    b.shift = 0
    k = configure(b, o, 0, hand=hand)
    if v is not None:
        y, p, x, z, s = v
        b.config = (float(y), float(p), float(x / 1000), float(z / 1000))
        b.shift = float(s / 1000)
    t = time.perf_counter()
    code = "PD" + k + ("LXH" if carry else "LH")
    res = (servo or Servo)(b, o, code).test(commit)
    res.update(wall=1000 * (time.perf_counter() - t), v=None if v is None else list(v))
    return res


def search(b, o, mem, mode, seed, cache=None, budget=5):
    t = time.perf_counter()
    prior, vs = candidates(b, o, mem, mode, seed)
    prep = (time.perf_counter() - t) * 1000
    trace = []
    for j, v in enumerate(vs[:budget]):
        key = None if v is None else tuple(v)
        if cache is None or key not in cache:
            z = execute(b, o, v)
            if cache is not None:
                cache[key] = z
        else:
            z = cache[key]
        trace.append(z)
        if z["accept"] or z["reason"] == "target_changed":
            break
    return dict(prior=prior, trace=trace, prep=prep)


def observe(b, pos, seed):
    b.reset(dict(pose=pos))
    b.seed = seed
    return detect(b.capture(b.d), seed, 0.255, True)


def worker(i):
    sizes.update(dims)
    b = RepairArm(i)
    mem = history()
    try:
        with (folder / f"run{i}.jsonl").open("w") as f:
            for n, angle in enumerate([-71, -35, -18, -4, 11, 26, 38, 70, None, None]):
                seed = 924000 + i * 100 + n
                rng = np.random.default_rng(seed)
                pos = [
                    n,
                    angle is None,
                    int(
                        rng.integers(-60, 61)
                        if angle is None
                        else angle + rng.integers(-4, 5)
                    ),
                    *rng.integers(-54, 55, 2).tolist(),
                ]
                o = observe(b, pos, seed)
                if o is None:
                    print(
                        json.dumps(dict(seed=seed, pos=pos, dim=dims[i], o=None)),
                        file=f,
                        flush=True,
                    )
                    continue
                row = dict(seed=seed, pos=pos, dim=dims[i], o=o)
                cache = {}
                for mode in ("base", "clip", "range"):
                    row[mode] = search(
                        b, o, mem, mode, seed, cache, 8 if mode == "range" else 5
                    )
                row["distinct"] = len(cache)
                z = row["range"]["trace"][:5][-1]
                if z["accept"]:
                    row["commit"] = execute(b, o, z["v"], True)
                print(json.dumps(row), file=f, flush=True)
    finally:
        b.close()
    print("done", i, flush=True)


if __name__ == "__main__":
    (folder / "memory.json").write_text(json.dumps(history()))
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(worker, dims))
