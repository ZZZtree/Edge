from angle_run import *


def read(prefix):
    rows = [
        json.loads(l) for f in sorted(dest2.glob(prefix + "*.jsonl")) for l in f.open()
    ]
    assert len(rows) == len(set(x["seed"] for x in rows)) == 36
    return rows


def suggest(o, history):
    # Select a trajectory family from independent sizes, then sample a bounded residual.
    costs = []
    for r in history:
        h = r["o"]
        d = np.linalg.norm(feature(o) - feature(h))
        costs.append(np.exp(-d * d / 3))
    ranked = []
    for name in ["straight", "side", "wrist", "both"]:
        for j in range(2):
            samples = [r["tests"][name][j] for r in history]
            ok = np.array([x["z"]["accept"] for x in samples])
            v = np.asarray(samples[0]["param"], float)
            score = (np.dot(costs, ok) + 0.5) / (sum(costs) + 1)
            ranked.append((float(score), name, j, v))
    ranked.sort(key=lambda t: -t[0])
    return ranked[:2]


def worker2(i):
    sizes.update(objects)
    b = AngleArm(i)
    rows = read("pool")
    hist = [x for x in rows if x["i"] != i]
    assert len(hist) == 30
    try:
        with (dest2 / f"fine{i}.jsonl").open("w") as f:
            for r in rows:
                if r["i"] != i:
                    continue
                o = reset(b, r["pos"], r["seed"], r["arm"])
                assert o == r["o"]
                t = time.perf_counter()
                scores = suggest(o, hist)
                ms = (time.perf_counter() - t) * 1000
                rec = dict(seed=r["seed"], ms=ms, fine=[])
                for score, name, j, v in scores:
                    # Preserve direction and perturbation ratios within a 70-110% envelope.
                    scale = 0.7 + 0.4 * score
                    w = v * scale
                    rec["fine"].append(
                        dict(
                            name=name,
                            index=j,
                            score=score,
                            param=w.tolist(),
                            z=attempt(b, o, w),
                        )
                    )
                print(json.dumps(rec), file=f, flush=True)
    finally:
        b.close()


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(worker2, objects))
