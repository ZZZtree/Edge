from servo_repair import *
import collections


def train():
    # No audit labels used. Only promote a winner confirmed in a second population.
    table = {}
    for cause in names:
        support = []
        for phase in ["learn", "gate"]:
            rows = [
                r["candidates"] for r in repairs(phase).values() if r["why"] == cause
            ]
            support.append(
                dict(
                    n=len(rows),
                    scores={k: sum(c[k]["accept"] for c in rows) for k in names},
                )
            )
        a, d = support
        win = max(names, key=lambda k: a["scores"][k])
        valid = min(a["n"], d["n"]) >= 3 and all(
            s["scores"][win] > s["scores"][cause] for s in support
        )
        table[cause] = dict(support=support, first=win if valid else cause)
    return table


def order(cause, mode, policy):
    if mode == "fixed":
        return names.copy()
    first = cause if mode == "reason" else policy[cause]["first"]
    return list(dict.fromkeys([first, cause, *names]))


def choose(candidates, cause, mode, policy, budget):
    trace = []
    while len(trace) < budget:
        k = next(k for k in order(cause, mode, policy) if k not in trace)
        trace.append(k)
        v = candidates[k]
        if v["accept"]:
            break
        cause = diagnose(v["reason"])
        if cause == "observe":
            break
    return trace


def evaluate(row, ex, policy, mode, budget, corr=None):
    old = play(row, prior, "rsi")
    key = old["order"][-1]
    v = row["options"][key]
    trace = []
    if budget and row["seed"] in ex:
        record = ex[row["seed"]]
        trace = choose(record["candidates"], record["why"], mode, policy, budget)
        key = trace[-1]
        v = record["candidates"][key]
    if corr and v["accept"]:
        v = corr[row["seed"]][key]
    return (
        int(v["accept"] and v["audit_ok"]),
        int(v["accept"] and not v["audit_ok"]),
        len(trace),
        key,
    )


if __name__ == "__main__":
    policy = train()
    print(policy)
    (root / "rules.json").write_text(json.dumps(policy, indent=2))
    for phase in ("known", "novel"):
        ex = repairs(phase)
        print(phase, len(ex))
        corrected = {
            r["seed"]: r["data"]
            for f in root.glob("correct_" + phase + "*")
            for r in map(json.loads, f.open())
        }
        for mode, n in [
            ("fixed", 0),
            ("fixed", 1),
            ("reason", 1),
            ("rsi", 1),
            ("fixed", 2),
            ("reason", 2),
            ("rsi", 2),
            ("rsi", 4),
        ]:
            print(
                mode,
                n,
                *[
                    np.sum(
                        [evaluate(r, ex, policy, mode, n, c)[:3] for r in load(phase)],
                        0,
                    )
                    for c in [None, corrected]
                ]
            )
