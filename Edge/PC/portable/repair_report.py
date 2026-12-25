from repair_live import *
import csv


def summary():
    policy = json.loads((root / "rules.json").read_text())
    assert policy == train()
    print("policy", [(k, v["first"]) for k, v in policy.items()])
    pairs = []
    for phase in ["known", "novel"]:
        ex = repairs(phase)
        corr = {
            r["seed"]: r["data"]
            for f in root.glob("correct_" + phase + "*")
            for r in map(json.loads, f.open())
        }
        assert len(corr) == 50 and all(
            v["accept"] for z in corr.values() for v in z.values()
        )
        for r in load(phase):
            cols = dict(
                phase=phase,
                seed=r["seed"],
                diameter=r["dim"][0],
                upright=r["pose"][1],
                angle=r["pose"][2],
            )
            for key, mode, budget, feedback in [
                ("base", "fixed", 0, False),
                ("fix2", "fixed", 2, False),
                ("reason2", "reason", 2, False),
                ("servo", "fixed", 0, True),
                ("servo_fixed", "fixed", 2, True),
                ("combined", "rsi", 2, True),
                ("expanded", "rsi", 4, True),
            ]:
                ok, fp, n, k = evaluate(
                    r, ex, policy, mode, budget, corr if feedback else None
                )
                cols.update(
                    {key: ok, key + "_fp": fp, key + "_tries": n, key + "_last": k}
                )
            pairs.append(cols)
    for k in [
        "base",
        "fix2",
        "reason2",
        "servo",
        "servo_fixed",
        "combined",
        "expanded",
    ]:
        print(
            k,
            sum(x[k] for x in pairs),
            sum(x[k + "_fp"] for x in pairs),
            sum(x[k + "_tries"] for x in pairs),
        )
    fresh_rows = []
    for f in sorted(root.glob("fresh_*.jsonl")):
        for x in map(json.loads, f.open()):
            for opt in x["options"].values():
                opt["cost"] = opt["ms"]
            z = x["result"]
            old = play(x, prior, "rsi")
            base = next(
                (t for k, t in x["trials"].items() if k.isdigit() and t["accept"]), None
            )
            fresh_rows.append(
                dict(
                    seed=x["seed"],
                    diameter=x["dim"][0],
                    upright=x["pose"][1],
                    angle=x["pose"][2],
                    base=old["win"],
                    base_fp=old["false"],
                    servo=int(bool(base and base["audit_ok"])),
                    passed=int(z is not None),
                    combined=int(x["ok"]),
                    order=" ".join(x["trials"]),
                    why=" ".join(t["reason"] for t in x["trials"].values()),
                )
            )
    assert len(fresh_rows) == 60
    for key in ["all", "upright", "flat", "steep", 19, 24, 33, 39, 49, 60]:
        g = [
            r
            for r in fresh_rows
            if key == "all"
            or key == "upright"
            and r["upright"]
            or key == "flat"
            and not r["upright"]
            or key == "steep"
            and not r["upright"]
            and abs(r["angle"]) >= 60
            or r["diameter"] == key
        ]
        print(
            key,
            len(g),
            [
                sum(r[k] for r in g)
                for k in ("base", "base_fp", "servo", "passed", "combined")
            ],
        )
    print("changes", collections.Counter(r["combined"] - r["base"] for r in fresh_rows))
    for n, l in [("paired", pairs), ("blind", fresh_rows)]:
        with (root / (n + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(l[0]))
            w.writeheader()
            w.writerows(l)


if __name__ == "__main__":
    summary()
