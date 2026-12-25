from repair_policy import *

fresh = {
    51: (19, 87),
    52: (24, 93),
    53: (33, 104),
    54: (39, 112),
    55: (49, 115),
    56: (60, 124),
}


def closed(b, row, policy):
    o = detect(b.capture(b.d), b.seed, 0.255, True)
    if not o:
        return dict(reason="no_vision")
    ids = (
        ["0", "2", "1"]
        if o["flat"] and abs(o["yaw"]) <= 45
        else ["0", "1"] if o["flat"] else ["0"]
    )
    trials = {}
    base = []

    def simulate(k):
        b.shift = b.axis = 0
        if k.isdigit():
            return run_case(b, row["pose"], row["seed"], int(k), Servo)
        return test(b, row, k, Servo)

    for k in rank(o, ids, prior, "rsi"):
        trials[k] = z = simulate(k)
        base.append(z)
        if z["accept"]:
            break
    if not z["accept"] and o["flat"]:
        cause = failure(base)
        for _ in range(2):
            if cause == "observe":
                break
            k = next(a for a in order(cause, "rsi", policy) if a not in trials)
            trials[k] = z = simulate(k)
            if z["accept"]:
                break
            cause = diagnose(z["reason"])
    result = None
    if z["accept"]:
        b.reset(dict(pose=row["pose"]))
        fresh_obs = detect(b.capture(b.d), b.seed, 0.255, True)
        if k.isdigit():
            b.shift = b.axis = 0
            g = configure(b, fresh_obs, int(k))
            result = Servo(b, fresh_obs, "PD" + g + "LXH").test(commit=True)
        else:
            result = test(b, row, k, Servo, True)
    return dict(
        trials=trials,
        result=result,
        ok=bool(result and result["accept"] and result["audit_ok"]),
    )


def worker(i):
    sizes.update(fresh)
    b = RepairArm(i)
    policy = json.loads((root / "rules.json").read_text())
    try:
        with (root / f"fresh_{i}.jsonl").open("w") as f:
            for n, center in enumerate([-72, -32, -17, -2, 12, 27, 39, 76, None, None]):
                seed = 620000 + i * 100 + n
                rng = np.random.default_rng(seed)
                yaw = (
                    int(rng.integers(-80, 81))
                    if center is None
                    else center + int(rng.integers(-5, 6))
                )
                pos = [n, center is None, yaw, *rng.integers(-55, 56, 2).tolist()]
                row = dict(i=i, dim=sizes[i], seed=seed, pose=pos)
                b.seed = seed
                b.reset(dict(pose=pos))
                old = {}
                for k in [0, 2, 1]:
                    b.shift = b.axis = 0
                    if k and (
                        not old["0"].get("sensor", {}).get("flat")
                        or k == 2
                        and abs(old["0"]["sensor"]["yaw"]) > 45
                    ):
                        continue
                    old[str(k)] = run_case(b, pos, seed, k)
                row["options"] = old
                b.reset(dict(pose=pos))
                outcome = closed(b, row, policy)
                print(json.dumps(dict(**row, **outcome)), file=f, flush=True)
    finally:
        b.close()
    print("done", i, flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(worker, fresh))
