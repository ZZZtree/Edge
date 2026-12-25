from angle_rsi import *
from collections import Counter
import csv


def data():
    yaw = {x["seed"]: x for x in read("yaw")}
    fine = {x["seed"]: x for x in read("fine")}
    for r in read("pool"):
        a = r["tests"]
        q = fine[r["seed"]]
        options = dict(a)
        options["yaw"] = yaw[r["seed"]]["tests"]
        options["rank"] = [a[x["name"]][x["index"]] for x in q["fine"]]
        options["fine"] = q["fine"]
        for mode, group in options.items():
            trace = []
            vs = []
            for x in [dict(param=[0] * 6, z=r["first"])] + group:
                z = x["z"]
                trace.append(z)
                vs.append(x["param"])
                if z["accept"] or z["reason"] == "target_changed":
                    break
            yield dict(
                seed=r["seed"],
                i=r["i"],
                angle=r["pos"][2],
                mode=mode,
                **metrics(trace),
                ms=sum(z["wall"] for z in trace)
                + (q["ms"] if len(trace) > 1 and mode in ["rank", "fine"] else 0),
                reason=trace[-1]["reason"],
                selected=json.dumps(vs[-1])
            )


if __name__ == "__main__":
    rows = list(data())
    with (dest2 / "metrics.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    for mode in dict.fromkeys(x["mode"] for x in rows):
        a = [x for x in rows if x["mode"] == mode]
        print(
            mode,
            *[sum(x[k] for x in a) for k in ["win", "false", "physics", "attempts"]],
            sum(x["win"] for x in a if abs(x["angle"]) > 45),
            round(np.mean([x["ms"] for x in a])),
            [x["seed"] for x in a if x["win"] and x["attempts"] > 1]
        )
    print(Counter(x["first"]["reason"] for x in read("pool")))
    print(Counter((x["angle"], x["win"]) for x in rows if x["mode"] == "straight"))
