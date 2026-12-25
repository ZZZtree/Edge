from risk_search import *
from risk_rank import rank as ranking, metrics, cases, replay


def online(b, o, mem, mode, seed):
    t = time.perf_counter()
    vs = pool_for(b, o, mem, seed)
    trace = []
    order = []
    if mode == "base":
        ids = range(len(vs))
    else:
        paths, checks = zip(*(probe_path(b, o, v) for v in vs))
        ids = ranking([(c, risk(o, v, mem)) for c, v in zip(checks, vs)], mode)
    for i in ids:
        z = execute(b, o, vs[i]) if mode == "base" else evaluate(b, o, vs[i], paths[i])
        order.append(i)
        trace.append(z)
        if z["accept"] or z["reason"] == "target_changed":
            break
    wall = (time.perf_counter() - t) * 1000
    actual = execute(b, o, vs[i], True) if trace and trace[-1]["accept"] else None
    return dict(
        seed=seed,
        mode=mode,
        order=str(order),
        wall=wall,
        actual=actual,
        **metrics(trace)
    )


if __name__ == "__main__":
    sizes.update(objects)
    mem = examples()
    with (out / "live.jsonl").open("w") as f:
        for i in objects:
            b = OneShot(i)
            try:
                for r in cases():
                    if r["dim"][0] != objects[i][0] or r["pos"][0] not in [2, 7]:
                        continue
                    for mode in (
                        ["base", "combined"]
                        if r["pos"][0] == 2
                        else ["combined", "base"]
                    ):
                        o = reset(b, r["pos"], r["seed"], r["arm"])
                        x = online(b, o, mem, mode, r["seed"])
                        pred = replay(r, mode, 6)
                        x["match"] = all(
                            x[k] == pred[k]
                            for k in ["order", "physics", "win", "false"]
                        )
                        print(json.dumps(x), file=f, flush=True)
            finally:
                b.close()
            print(i, flush=True)
