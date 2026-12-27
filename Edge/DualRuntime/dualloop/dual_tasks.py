"""Simulation-only phase tests. Atomic dual-arm batches under the existing Journal."""

from .dual_world import Dual, np, Path, time, json, sys
from .dual_drawer import move, opened, placement, insert
from .dual_try import retreat
from .body_gate import LeaseManager
from .journey import Journal


def require(cond, message):
    if not cond:
        raise RuntimeError(message)


def grip(w, j):
    return w.status()[j][0] >= 40 and w.tail[-1][0][j] == 3


def lifted(w, j):
    _, height, table = w.status()[j]
    return grip(w, j) and 90 <= height <= 110 and not table


def gate(w, condition, reason):
    require(condition, reason)
    w.events.append(
        dict(event=reason, tick=w.ticks, status=w.status(), contacts=w.tail[-1][0])
    )


def correct(w, j):
    _, height, table = w.status()[j]
    if not w.joined and grip(w, j) and not table and 80 <= height < 90:
        w.events.append(dict(event="trim_height", tick=w.ticks, arm=j, mm=height))
        move(w, j, [0, 0, (101 - height) / 1000], 350)
        for _ in range(210):
            w.step()


def grasp(w, mode):
    if mode == "serial":
        w.advance([0])
        correct(w, 0)
        gate(w, lifted(w, 0), "left_lifted")
        w.advance([1])
    else:
        w.advance({"left": [0], "right": [1], "both": [0, 1]}[mode])
    for j in {"left": [0], "right": [1], "serial": [1], "both": [0, 1]}[mode]:
        correct(w, j)
    for j in [0] if mode == "left" else [1] if mode == "right" else [0, 1]:
        require(lifted(w, j), "lr"[j] + "_hold_failed")


def arrive(w):
    w.advance([0, 1], 0, 1570)
    w.advance([0], 1570, 2170)
    gate(w, grip(w, 0), "left_secured")


def follow(w):
    require(grip(w, 0), "stale_left")
    w.advance([1], 1570, 2170)
    gate(w, grip(w, 1) and grip(w, 0), "both_secured")
    w.advance([0, 1], 2170)
    require(
        all(
            grip(w, j) and 80 <= w.status()[j][1] <= 120 and not w.status()[j][2]
            for j in (0, 1)
        ),
        "dual_lift_failed",
    )


def exchange(w, fail=False):
    require(grip(w, 0), "stale_left")
    for t in range(2170, len(w.stages)):
        w.cmd[:, :7] = w.path[:, t, :7]
        w.step()
    gate(w, lifted(w, 0), "left_holds_receiver_aligned")
    for t in range(1570, 2170):
        if not fail:
            w.cmd[1, 7:] = w.path[1, t, 7:]
        w.step()
    gate(
        w,
        grip(w, 0)
        and grip(w, 1)
        and min(w.z() - w.heights) > 80
        and not any(w.tail[-1][1]),
        "receiver_verified",
    )

    def guard(b):
        require(not any(b.tail[-1][1]), "dropped")
        require(any(q[0][1] == 3 for q in b.tail[-10:]), "receiver_lost")

    w.monitor = guard
    w.events.append(dict(event="begin_release", tick=w.ticks))
    for t in range(2169, 1569, -1):
        w.cmd[0, 7:] = w.path[0, t, 7:]
        w.step()
    retreat(w, [0, 0, 0.12])
    for _ in range(500):
        w.step()
    gate(
        w,
        all(f[0] == 0 and f[1] == 3 for f, _ in w.tail[-200:])
        and min(w.z() - w.heights) > 80
        and not any("l_" in x for pair in w.b.robot.contacts(w.d) for x in pair),
        "right_only",
    )
    w.monitor = None


def sweep(w, indices):
    for t in np.r_[np.linspace(0, 1, 1400), np.linspace(1, 0, 1400)]:
        for j in indices:
            q = w.path[j, 300].copy()
            q[1] -= 1.08
            w.cmd[j] = w.home[j] + (q - w.home[j]) * t * t * (3 - 2 * t)
        w.step()
        if t == 1:
            for j in indices:
                require(
                    abs(w.d.body("lr"[j] + "_arm_link7").xpos[1]) < 0.025, "miss_zone"
                )
    for j in indices:
        require(abs(w.d.body("lr"[j] + "_arm_link7").xpos[1]) > 0.15, "occupied")


def zone(w):
    leases = LeaseManager()
    for j, side in enumerate("lr"):
        require(leases.acquire_all(side, (side, "center"))[0], "lease_failed")
        if not j:
            gate(
                w,
                not leases.acquire_all("r", ("r", "center"))[0]
                and leases.blocking(("r",)) is None,
                "right_waits",
            )
        sweep(w, [j])
        leases.release(side, confirm=True)
        w.events.append(dict(event=side + "_clear", tick=w.ticks))
    require(leases.blocking(("center", "l", "r")) is None, "leak")


def prepare(w):
    w.advance([0, 1], 0, 2170)
    w.advance([1], 2170)
    gate(w, grip(w, 0) and lifted(w, 1), "handle_and_can")


def pull(w, blocked=False):
    if not blocked:
        move(w, 0, [-0.075, 0, 0], 1050)
    for _ in range(300):
        w.step()
    gate(
        w,
        opened(w) > 60 and grip(w, 0) and grip(w, 1) and w.status()[1][1] > 80,
        "drawer_open",
    )


def inside(w):
    pos = placement(w)
    axis = w.d.body("object").xmat.reshape(3, 3)[:, 0]
    ext = np.abs(axis) * 60.5 + 24.5 * np.sqrt(np.maximum(0, 1 - axis**2))
    pairs = w.b.robot.contacts(w.d)
    return bool(
        np.all(abs(pos[:2]) + ext[:2] < [88, 102])
        and abs(pos[2] - ext[2]) < 2
        and ("left_item", "object") in pairs
        and not any("object" in p and p != ("left_item", "object") for p in pairs)
    )


def store(w):
    require(opened(w) > 60 and grip(w, 1) and grip(w, 0), "stale_drawer")

    def monitor(b):
        require(opened(b) > 60, "drawer_reclosed")
        require(any(q[0][0] == 3 for q in b.tail[-25:]), "lost_handle")

    w.monitor = monitor
    insert(w)
    hist = []
    for _ in range(200):
        w.step()
        hist.append(placement(w))
        require(inside(w), "outside")
    gate(w, np.linalg.norm(np.ptp(hist, axis=0)) < 2, "inside_stable")
    w.monitor = None


def close(w):
    require(
        inside(w) and grip(w, 0) and w.d.body("r_arm_link7").xpos[2] > -0.06,
        "unsafe_close",
    )
    move(w, 0, [0.075, 0, 0], 1050)
    for t in range(2169, 1569, -1):
        w.cmd[0, 7:] = w.path[0, t, 7:]
        w.step()
    for _ in range(1000):
        w.step()
    if w.tail[-1][0][0]:
        w.events.append(dict(event="clear_handle", tick=w.ticks, contacts=w.tail[-1][0]))
        move(w, 0, [0.012, 0, 0.08], 770)
    hist = []
    for _ in range(200):
        w.step()
        require(abs(opened(w)) < 5, "close_gap")
        require(inside(w), "close_position")
        require(w.tail[-1][0] == [0, 0], "close_contact")
        hist.append(placement(w))
    require(np.linalg.norm(np.ptp(hist, axis=0)) < 2, "unstable_close")


def nodes(mode):
    if mode in ("serial", "both", "left", "right"):
        return [(mode, lambda w: grasp(w, mode))]
    if mode == "zone":
        return [("exclusive", zone)]
    if mode == "collision":
        return [("unguarded", lambda w: sweep(w, [0, 1]))]
    if mode in ("drawer", "jam"):
        return [
            ("prepare", prepare),
            ("pull", lambda w: pull(w, mode == "jam")),
            ("store", store),
            ("close", close),
        ]
    if mode == "together":
        return [("lift", lambda w: grasp(w, "both"))]
    if mode == "dependent":
        return [("arrive", arrive), ("follow", follow)]
    if mode in ("exchange", "miss"):
        return [("arrive", arrive), ("exchange", lambda w: exchange(w, mode == "miss"))]
    raise ValueError(mode)


def run(w, mode, shift, journal, key, out):
    w.reset(shift=shift)
    tasks = nodes(mode)
    journal.plan(
        key,
        0,
        {
            name: dict(deps=[tasks[k - 1][0]] if k else [])
            for k, (name, _) in enumerate(tasks)
        },
    )
    error = None
    start = time.monotonic()
    for name, fn in tasks:
        rev, ready = journal.ready(key)
        require(name in ready, "invalid dependency")
        ticket = journal.start(key, rev, name)
        try:
            fn(w)
        except RuntimeError as e:
            error = str(e)
        evidence = dict(
            node=name, tick=w.ticks, ok=error is None, status=w.status(), error=error
        )
        if w.drawer:
            evidence.update(opening=opened(w), can_mm=placement(w).round(2).tolist())
        w.events.append(evidence)
        journal.finish(key, ticket, name, error is None, evidence)
        if error:
            assert not journal.ready(key)[1]
            break
    r = dict(
        key=key,
        target=w.i,
        mode=mode,
        shift=shift,
        ok=error is None,
        reason=error,
        sim_s=w.ticks * w.dt,
        wall_s=round(time.monotonic() - start, 4),
        events=w.events,
        collision=w.collision,
    )
    if shift == (0, 0):
        np.savez_compressed(out / (key + ".npz"), q=np.array(w.snapshots), step=40)
    return r


if __name__ == "__main__":
    out = Path(sys.argv[2])
    out.mkdir(exist_ok=False, parents=True)
    j = Journal(out / "results.db")
    with (out / "results.jsonl").open("x", encoding="utf8") as f:
        for item, kind, modes in [
            (103, False, ["left", "right", "serial", "both"]),
            (5, False, ["left", "right", "serial", "both"]),
            (103, True, ["dependent"]),
            (103, False, ["collision", "zone"]),
            (103, True, ["miss", "exchange", "together"]),
            (103, "drawer", ["jam", "drawer"]),
        ]:
            w = Dual(sys.argv[1], item, kind)
            shifts = (
                [(0, 0)]
                if "zone" in modes
                else [(0, 0), (2, -2), (-2, 2)] if "--sweep" in sys.argv else [(0, 0)]
            )
            for k, shift in enumerate(shifts):
                for mode in modes[:: 1 if k % 2 == 0 else -1]:
                    if k and mode in ("miss", "jam"):
                        continue
                    key = f"{item}_{mode}_{k}"
                    r = run(w, mode, shift, j, key, out)
                    print(json.dumps(r), file=f, flush=True)
                    print(key, r["ok"], r["reason"], r["sim_s"], flush=True)
    j.close()
