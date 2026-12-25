from pose_ik import Branches, R, np


def paths(b, p, mat, seed, ik):
    a = b.robot
    quat = R.from_matrix(mat).as_quat()[[3, 0, 1, 2]]
    cnt = 0
    hit = 0
    for q in ik.candidates(p, mat, seed, 360):
        cnt += 1
        a.fk(q)
        if a.contacts(a.d):
            continue
        hit += 1
        if not a.check(a.path(seed, q)):
            return q, "ok"
    return None, "path_collision" if hit else "end_collision" if cnt else "no_branch"


def diagnose(idx):
    from BrainDesk import Desk, DEFAULT
    from angle_rsi import attempt
    import json

    layout = [p[:] for p in DEFAULT]
    layout[0], layout[idx] = layout[idx], layout[0]
    b = Desk(layout, idx)
    ik = Branches(b.robot)
    original = b.robot.solve

    def solve(side, target, seed):
        if not trace:
            p, r = target
            trace.append(
                paths(b, p, R.from_quat(r[[1, 2, 3, 0]]).as_matrix(), b.start, ik)
            )
            return trace[0][0]
        if trace[0][0] is None:
            return None
        q = original(side, target, seed)
        if q is None:
            p, r = target
            v, status = paths(b, p, R.from_quat(r[[1, 2, 3, 0]]).as_matrix(), seed, ik)
            trace.append((v, status))
            if v is not None and np.max(abs(v[27:34] - seed[27:34])) < 0.2:
                return v
        return q

    b.robot.solve = solve
    try:
        with open(f"results/path{idx}.jsonl", "w") as f:
            for _, yaw, o, old in map(json.loads, open(f"results/pose{idx}.jsonl")):
                b.reset(dict(pose=[0, False, yaw, 15, 10]))
                for _ in range(60):
                    b.step(b.d, b.start, np.zeros(20))
                b.origin = b.d.xpos[b.obj].copy()
                y = o["yaw"]
                base = np.clip(y if abs(y) >= 7 else 0, -8, 19)
                for name, dy in [
                    ("aligned", y - base),
                    ("reverse", y - base - 180 * np.sign(y)),
                ]:
                    trace = []
                    result = attempt(b, o, [0, 0, 0, dy, 0, 0])
                    print(
                        json.dumps(
                            [
                                idx,
                                yaw,
                                name,
                                old[name][0],
                                trace[0][1],
                                result["reason"],
                                result["audit_ok"],
                            ]
                        ),
                        file=f,
                        flush=True,
                    )
    finally:
        b.close()


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(4) as p:
        list(p.map(diagnose, range(4)))
