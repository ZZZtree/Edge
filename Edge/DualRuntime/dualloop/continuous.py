"""Multi-object MuJoCo regression. One Engine, one model and one committed world per chain."""

import argparse, json, time, threading
from pathlib import Path
from . import demo
from .table import verify, np, detect
from .object_events import ObjectEvents, parse
from .longrun import physical
from .continuation import save_world
from .journey import Journal


def attach(b):
    b.home = b.start[:54].copy()
    b.vision = "raw"
    b.remember = True
    b.scene_names = {i: "object" if i == b.i else f"prop{i}" for i in b.objects}
    b.ids = {i: b.m.body(name).id for i, name in b.scene_names.items()}
    # Remap only the controller's contact labels. Verification uses real body names.
    original = b.robot.contacts

    def contacts(d):
        active = b.scene_names[b.i]
        return [
            tuple(
                "object" if s == active else ("inactive" if s == "object" else s)
                for s in p
            )
            for p in original(d)
        ]

    b.robot.contacts = contacts
    b.active_contact_label = "object"
    b.owner = threading.get_ident()


def select(b, i):
    assert b.owner == threading.get_ident()
    b.i = i
    b.obj = b.ids[i]
    b.other = [v for k, v in b.ids.items() if k != i]
    for j, name in b.scene_names.items():
        for fixture in ("table", "tray", "bin"):
            pair = frozenset((fixture, name))
            if j == i:
                b.robot.ignored.discard(pair)
            else:
                b.robot.ignored.add(pair)
    b.origin = b.d.xpos[b.obj].copy()
    b.initial_time = b.d.time
    b.anchor = None
    b.track = None
    # Existing collision planner excludes only the active object during approach.
    # Use its free joint address instead of assuming it is the last body.
    b.start = b.d.qpos.copy()
    addr = int(b.m.jnt_qposadr[b.m.body_jntadr[b.obj]])
    b.start[addr : addr + 3] = 2.0
    b.commit_preview = True


def retreat(b, c):
    import copy

    d = copy.copy(b.d)
    start = d.qpos.copy()
    start[34:54] = b.pre
    before = d.xpos[list(b.ids.values())].copy()
    for index in range(1, 1001):
        t = index / 1000
        q = start.copy()
        q[27:54] += (b.home[27:54] - start[27:54]) * (3 * t * t - 2 * t * t * t)
        c.check()
        b.step(d, q, q[34:54])
        if d.warning.number.any():
            return "unstable"
        if any(
            any(s.startswith(("r_", "l_")) for s in pair)
            for pair in b.robot.contacts(d)
        ):
            return "collision"
        if (
            np.max(np.linalg.norm(d.xpos[list(b.ids.values())] - before, axis=1))
            > 0.005
        ):
            return "drift"
    b.d = d
    return "ok"


def run(seed, layout, sequence, backend, journal, key, topology, home, scene=None, predictive=None, deps=None):
    owners = []
    finished = {}
    rows = []
    snapshots = []

    permits = {t: threading.Event() for t, _ in sequence}
    by_text = {}

    def execute(c):
        target, goal = by_text[c.order.text]
        while not permits[target].wait(0.02):
            c.check()
        c.check()
        if not owners:
            objects, bins, _, _ = demo.sample(seed)
            if layout == "pair":
                objects = {
                    5: demo.sample(277)[0][5],
                    103: demo.sample(815)[0][103],
                    102: [-100, -200, 0],
                }
            if scene is not None:
                objects = scene
            b = demo.World(objects, bins, 5 if layout == "pair" else sequence[0][0])
            owners.append(b)
            attach(b)
            b.object_events = tracker
        b = owners[0]
        demo.guard()
        initial = b.d
        before = initial.qpos.copy()
        select(b, target)
        t0 = float(initial.time)
        previous = {i: verify(b, b.d, i, g) for i, g in finished.items()}
        if any(v != "ok" for v in previous.values()):
            raise RuntimeError("previous placement invalid")
        try:
            result = demo.run_one(b, demo.actions[goal], "new", c)
            if result["ok"] and goal == "持":
                result["ok"], result["facts"] = physical(b, goal)
                if not result["ok"]:
                    result["stage"] = "unverified"
            if result["ok"] and goal in ("盘", "盒"):
                if home:
                    result["return"] = retreat(b, c)
                    if result["return"] != "ok":
                        result.update(ok=False, stage="retreat_failed")
                result["postcheck"] = verify(b, b.d, target, goal)
                if result["postcheck"] != "ok":
                    result.update(ok=False, stage="postcheck")
            checked = {i: verify(b, b.d, i, g) for i, g in finished.items()}
            if any(v != "ok" for v in checked.values()):
                result.update(ok=False, stage="prior_displaced")
            c.check()
            if not result["ok"]:
                b.d = initial
        except BaseException:
            b.d = initial
            raise
        if not result["ok"] and (
            not np.array_equal(before, b.d.qpos) or t0 != b.d.time
        ):
            raise RuntimeError("failed branch changed world")
        if result["ok"] and b.d.time <= t0:
            raise RuntimeError("no progression")
        if result["ok"] and goal in ("盘", "盒"):
            finished[target] = goal
        checks = {i: verify(b, b.d, i, g) for i, g in finished.items()}
        if any(x != "ok" for x in checks.values()):
            raise RuntimeError("committed placement lost")
        result.update(
            before=t0,
            after=float(b.d.time),
            checks=checks,
            pos_mm={
                i: (b.d.xpos[j] * 1000).round(3).tolist() for i, j in b.ids.items()
            },
            pre_mm={
                i: (initial.xpos[j] * 1000).round(3).tolist() for i, j in b.ids.items()
            },
        )
        snapshots[:] = [save_world(b)]
        return result

    spec = {str(i): dict(target=i, goal=g) for i, g in sequence}
    if topology == "chain":
        for prev, nxt in zip(sequence, sequence[1:]):
            spec[str(nxt[0])]["deps"] = [str(prev[0])]
    elif topology == "mixed":
        spec[str(sequence[2][0])]["deps"] = [str(sequence[0][0])]
    if deps is not None:
        for i, parents in deps.items():
            spec[str(i)]["deps"] = list(map(str, parents))
    tracker = ObjectEvents(spec, predictive) if predictive is not None else None
    blocked = []
    journal.plan(key, 0, spec)
    e = demo.Engine(
        backend, execute, on_motion_close=lambda: owners and owners.pop().close(),
        after_motion=(lambda c, r: tracker.after(c, r, owners[0], detect)) if tracker else None
    )
    try:

        def submit(target, goal):
            name, w, *_ = demo.CAT[target]
            text = (
                "请把"
                + name
                + {"盘": "放到托盘上", "盒": "放入盒子", "持": "抬升10厘米并保持"}[goal]
            )
            by_text[text] = (target, goal)
            return text, e.submit(demo.Order(seed, text, w, goal))

        waiting = {}
        for target, goal in sequence:
            rev, ready = journal.ready(key)
            for t, g in sequence:
                if str(t) in ready and t not in waiting:
                    waiting[t] = submit(t, g)
            if str(target) not in ready:
                blocked.append(target)
                continue
            ticket = journal.start(key, rev, str(target))
            started = time.monotonic()
            permits[target].set()
            text, future = waiting[target]
            out = future.result(130)
            r = out.get("result", {})
            if "checks" not in r:
                raise RuntimeError(out)
            if rows:
                last = rows[-1]["result"]
                assert last["after"] == r["before"] and last["pos_mm"] == r["pre_mm"]
            ok = out["status"] == "done"
            journal.finish(
                key,
                ticket,
                str(target),
                ok,
                dict(stage=r["stage"], checks=r["checks"]),
                snapshots[-1],
            )
            row = dict(
                target=target,
                text=text,
                goal=goal,
                ok=ok,
                seconds=round(time.monotonic() - started, 3),
                result=r,
            )
            rows.append(row)
            print(
                key,
                text,
                ok,
                r["stage"],
                len(r["trace"]),
                round(r["after"], 3),
                r["checks"],
                flush=True,
            )
    finally:
        if any(not f.done() for _, f in waiting.values()):
            e.cancel()
        e.close()
        if tracker:
            tracker.invalidate("closed")
    return dict(
        key=key,
        topology=topology,
        spec=spec,
        blocked=blocked,
        rows=rows,
        events=e.events,
        ok=not blocked and all(x["ok"] for x in rows),
        lifecycle=tracker.events if tracker else [],
        relations=tracker.links if tracker else {},
        worlds=1,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--layout", choices=["pair", "sample"], default="pair")
    p.add_argument("--seeds", type=int, nargs="+", default=[277])
    p.add_argument("--targets", type=int, nargs="+", default=[5, 103, 102])
    p.add_argument("--goals", default="盘盒持")
    p.add_argument(
        "--topology", choices=["independent", "mixed", "chain"], default="independent"
    )
    p.add_argument("--home", action="store_true")
    p.add_argument("--brain", action="store_true")
    p.add_argument("--object-events", action="store_true")
    p.add_argument("--prompt")
    args = p.parse_args()
    deps = None
    if args.prompt:
        seq, deps = parse(args.prompt, demo.CAT)
        args.targets, args.goals = zip(*seq)
        args.topology = "prompt"
    if (
        not args.targets
        or (args.topology == "mixed" and len(args.targets) != 3)
        or len(set(args.targets)) != len(args.goals)
        or len(args.targets) != len(args.goals)
        or "持" in args.goals[:-1]
    ):
        p.error("distinct targets and hold only last")
    args.output.mkdir(parents=True, exist_ok=False)
    j = Journal(args.output / "checkpoints.db")
    backend = demo.Brain() if args.brain else demo.replay
    try:
        for seed in args.seeds:
            r = run(
                seed,
                args.layout,
                list(zip(args.targets, args.goals)),
                backend,
                j,
                f"{args.layout}-{seed}",
                args.topology,
                args.home, predictive=args.object_events or None, deps=deps,
            )
            with (args.output / "runs.jsonl").open("a", encoding="utf8") as f:
                print(json.dumps(r, ensure_ascii=False), file=f)
    finally:
        if args.brain:
            backend.close()
        j.close()


if __name__ == "__main__":
    main()
