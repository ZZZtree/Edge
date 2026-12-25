from angle_stats import *


def online(b, o, hist, mode):
    t = time.perf_counter()
    trace = [attempt(b, o, [0] * 6)]
    if not trace[0]["accept"] and trace[0]["reason"] != "target_changed":
        if mode == "fine":
            vs = [v * (0.7 + 0.4 * score) for score, name, j, v in suggest(o, hist)]
        else:
            vs = [[0, 0, 0, s * 4, s * 3, s * 1.5] for s in (-1, 1)]
        for v in vs:
            z = attempt(b, o, v)
            trace.append(z)
            if z["accept"] or z["reason"] == "target_changed":
                break
    return dict(mode=mode, wall=1000 * (time.perf_counter() - t), **metrics(trace))


if __name__ == "__main__":
    sizes.update(objects)
    rows = read("pool")
    expected = {(x["seed"], x["mode"]): x for x in data()}
    with (dest2 / "serial.jsonl").open("w") as f:
        for i in objects:
            b = AngleArm(i)
            hist = [r for r in rows if r["i"] != i]
            try:
                for r in rows:
                    if r["i"] != i or abs(r["pos"][2]) != 52:
                        continue
                    for m in (
                        ["straight", "fine"]
                        if r["pos"][2] < 0
                        else ["fine", "straight"]
                    ):
                        o = reset(b, r["pos"], r["seed"], r["arm"])
                        x = online(b, o, hist, m)
                        assert all(
                            x[k] == expected[r["seed"], m][k]
                            for k in ["win", "false", "attempts", "physics"]
                        )
                        print(json.dumps(dict(seed=r["seed"], **x)), file=f, flush=True)
            finally:
                b.close()
