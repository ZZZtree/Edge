import csv, json
from pathlib import Path
from collections import Counter

out = Path("results/brain3/risk")


def rank(items, mode):
    def score(i):
        c, m = items[i]
        s = -0.04 * i
        if mode in ("joint", "combined"):
            s += 0.4 * min(c["margin"], 0.15) - 0.025 * c["travel"]
        if mode in ("negative", "combined", "history"):
            s -= m["failure"]
        if mode in ("positive", "combined", "history"):
            s += 0.5 * m["success"]
        return s

    if mode == "base":
        return list(range(len(items)))
    return sorted(
        [i for i, (c, m) in enumerate(items) if not c["reject"]],
        key=score,
        reverse=True,
    )


def metrics(trace):
    calls = [z for z in trace if z["sim"] > 0]

    def ok(z):
        return z["accept"] and z["audit_ok"]

    return dict(
        win=int(bool(trace and ok(trace[-1]))),
        false=int(bool(trace and trace[-1]["accept"] and not trace[-1]["audit_ok"])),
        first=int(bool(calls and ok(calls[0]))),
        physics=len(calls),
        attempts=len(trace),
    )


def replay(row, mode, budget):
    a = row["options"]
    trace = []
    order = []
    for i in rank([(x["check"], x["memory"]) for x in a], mode):
        z = a[i]["result"]
        trace.append(z)
        order.append(i)
        if (
            z["accept"]
            or z["reason"] == "target_changed"
            or metrics(trace)["physics"] >= budget
        ):
            break
    return dict(
        seed=row["seed"],
        diameter=row["dim"][0],
        mode=mode,
        budget=budget,
        order=str(order),
        **metrics(trace)
    )


def cases():
    return [json.loads(l) for f in sorted(out.glob("cases*.jsonl")) for l in f.open()]


if __name__ == "__main__":
    rows = cases()
    assert len(set(x["seed"] for x in rows)) == len(rows) == 60
    assert not {x["seed"] for x in rows}.intersection(
        x["seed"] for x in json.loads((out / "memory.json").read_text())
    )
    print(Counter(y["check"]["reject"] for x in rows for y in x["options"]))
    data = []
    for budget in (6, 2):
        for mode in [
            "base",
            "check",
            "joint",
            "positive",
            "negative",
            "history",
            "combined",
        ]:
            part = [replay(x, mode, budget) for x in rows]
            data += part
            print(
                budget,
                mode,
                *[
                    sum(x[k] for x in part)
                    for k in ["win", "false", "first", "physics", "attempts"]
                ]
            )
    with (out / "paired.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=data[0])
        w.writeheader()
        w.writerows(data)
