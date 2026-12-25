from risk_search import *
from risk_rank import cases


def expand(i):
    sizes.update(objects)
    b = OneShot(i)
    mem = examples()
    try:
        with (out / f"extra{i}.jsonl").open("w") as f:
            for r in cases():
                if objects[i][0] != r["dim"][0] or any(
                    x["result"]["accept"] or x["result"]["reason"] == "target_changed"
                    for x in r["options"]
                ):
                    continue
                seed = r["seed"]
                o = reset(b, r["pos"], seed, r["arm"])
                assert o == r["o"]
                p = estimate(o, mem)
                k = configure(b, o, 2)
                y, a, x, z = b.config
                center = np.array([y, a, x * 1000, z * 1000, 0])
                samples = np.random.default_rng(seed + 702).normal(size=(4, 5))
                for mode in ["local", "range"]:
                    trace = []
                    for u in samples:
                        if mode == "range" and p:
                            v = np.clip(
                                p["mu"] + np.linalg.cholesky(p["cov"]) @ u,
                                p["lo"],
                                p["hi"],
                            )
                        else:
                            v = np.clip(
                                center + u * [6, 3, 5, 3, 6], bounds[:, 0], bounds[:, 1]
                            )
                        v = physical(b, o, k, v)
                        res = execute(b, o, v)
                        trace.append(res)
                        if res["accept"] or res["reason"] == "target_changed":
                            break
                    print(
                        json.dumps(dict(seed=seed, mode=mode, prior=p, trace=trace)),
                        file=f,
                        flush=True,
                    )
    finally:
        b.close()


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(expand, objects))
