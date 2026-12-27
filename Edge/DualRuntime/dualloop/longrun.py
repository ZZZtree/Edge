"""Simulation only: one durable observe -> manipulate -> verify chain per world."""

import json, time, os, platform, sys
from pathlib import Path
from .journey import Journal
from .continuation import save_world, load_world, place
from .branches import BranchPool, Selector, snapshot, restore
from .experience import Memory, candidate


def physical(b, goal):
    z = float(b.d.xpos[b.obj, 2] - b.origin[2])
    x = float(b.d.xpos[b.obj, 0] - b.origin[0])
    name = b.m.body(b.obj).name
    contact = any(
        name in pair and any(s.startswith("r_") for s in pair)
        for pair in b.robot.contacts(b.d)
    )
    if goal in ("持", "右"):
        return bool(
            contact and 0.08 <= z <= 0.12 and (goal == "持" or abs(x - 0.10) < 0.02)
        ), dict(z=z, x=x, contact=contact)
    raise ValueError("unsupported physical postcondition")


def chain(
    demo,
    journal,
    key,
    order,
    memory,
    pool,
    version=None,
    limit=7,
    pause=False,
    planner=None,
    failed=None,
    destination=None,
):
    if order.goal not in ("持", "右"):
        raise ValueError("hold or shift only")
    demo.guard()
    spec = {
        "observe": {"seed": order.seed, "scope": memory.scope},
        "move": {"deps": ["observe"], "text": order.text, "goal": order.goal},
        "verify": {"deps": ["move"]},
    }
    if destination:
        if destination not in ("盘", "盒") or order.goal != "持":
            raise ValueError("transfer requires lift")
        spec["place"] = {"deps": ["move"], "destination": destination}
        spec["verify"]["deps"] = ["place"]
    rev, doc = journal.load(key)
    if not doc:
        journal.plan(key, rev, spec)
    elif {k: n["spec"] for k, n in doc["nodes"].items()} != spec:
        if (
            not destination
            or doc["nodes"]["observe"]["spec"] != spec["observe"]
            or doc["nodes"]["move"]["spec"] != spec["move"]
            or doc["nodes"].get("place", {}).get("status", "pending")
            not in ("pending", "failed")
        ):
            raise ValueError("world or goal changed")
        journal.plan(key, rev, spec)
        rev, doc = journal.load(key)
    start = time.monotonic()
    summary = dict(
        seed=order.seed, ok=False, attempts=0, trace=[], stats={}, recovered=bool(doc)
    )
    prior = []
    if doc and destination:
        last = doc["nodes"].get("place", {}).get("evidence", {})
        if last.get("stage") == "transfer_failed":
            prior = last.get("facts", [])
    worlds = []

    def perform(c):
        if not worlds:
            b = demo.World(*demo.sample(order.seed)[:3])
            worlds.append(b)
            b.vision = "raw"
            b.remember = True
            if doc and doc["world"] is not None:
                load_world(b, doc["world"])
        b = worlds[0]
        if destination and step in ("place", "verify", "resume"):
            held, facts = physical(b, order.goal)
            return place(b, c, step, destination, held, facts, order.width, prior)
        if step in ("verify", "resume"):
            ok, facts = physical(b, order.goal)
            return dict(ok=ok, stage="verified" if ok else "lost", facts=facts)
        b.commit_preview = True
        if c.goal != "观":
            select = Selector(c, memory, version, pool, limit, failed)
            c.select_candidates = select
        r = demo.run_one(b, demo.actions[c.goal], "new", c)
        if c.goal != "观":
            summary["stats"] = select.stats
            summary["attempts"] += len(r["trace"])
            summary["trace"] += r["trace"]
            if r["trace"]:
                episodes.append((select.context, r["trace"]))
                if failed is not None:
                    for row in r["trace"]:
                        if row["reason"].startswith("IK_"):
                            failed.add(
                                (select.exact, candidate((row["param"], row["elbow"])))
                            )
            if r["ok"]:
                ok, facts = physical(b, order.goal)
                r.update(ok=ok, facts=facts)
                if not ok:
                    r["stage"] = "unverified"
        return r

    latest = []

    def execute(c):
        result = perform(c)
        latest[:] = [save_world(worlds[0])]
        return result

    episodes = []
    e = demo.Engine(
        planner or demo.replay,
        execute,
        on_motion_close=lambda: worlds and worlds.pop().close(),
    )
    try:
        if doc:
            # Reconstruct the simulation before deciding whether a persisted effect still holds.
            step = "resume"
            proof = e.submit(demo.order(order.seed, "观")).result(125)
            if "result" not in proof:
                raise RuntimeError(proof)

            def reconcile(k, n):
                if k == "observe":
                    return True if proof["result"]["ok"] else False
                if k in ("place", "verify") and destination:
                    if proof["result"]["stage"] == "placed":
                        return True
                    return (
                        False
                        if proof["result"]["stage"] == "held" and n["status"] != "done"
                        else None
                    )
                if proof["result"]["ok"]:
                    return True
                if n["status"] in ("running", "uncertain", "done"):
                    return None
                return False

            journal.reconcile(key, rev, reconcile)
        while True:
            rev, ready = journal.ready(key)
            if not ready:
                break
            step = ready[0]
            ticket = journal.start(key, rev, step)
            request = order if step == "move" else demo.order(order.seed, "观")
            response = e.submit(request).result(125)
            r = response.get("result", {})
            summary["stage"] = r.get("stage", response["status"])
            passed = response["status"] == "done" and r.get("ok", False)
            evidence = dict(stage=summary["stage"], facts=r.get("facts"))
            verified = (
                bool(passed)
                if response["status"] in ("done", "failed")
                and r.get("stage") != "unverified"
                else None
            )
            journal.finish(
                key, ticket, step, verified, evidence, latest[0] if latest else None
            )
            if not passed or (pause and step == "move"):
                break
        _, state = journal.load(key)
        summary["states"] = {k: n["status"] for k, n in state["nodes"].items()}
        summary["ok"] = all(v == "done" for v in summary["states"].values())
        for ctx, rows in episodes:
            for row in rows:
                reason = (row["post"] or [row["reason"]])[-1]
                if reason == "ok" and not row["audit"]:
                    reason = "audit_failed"
                memory.add(
                    ctx,
                    (row["param"], row["elbow"]),
                    reason,
                    row["grasp_ms"],
                    summary["ok"]
                    and reason == "ok"
                    and row is rows[-1]
                    and rows is episodes[-1][1],
                )
        return summary
    finally:
        e.close()
        summary["seconds"] = round(time.monotonic() - start, 4)
        summary["events"] = e.events


def main():
    import argparse
    from . import demo

    a = argparse.ArgumentParser()
    a.add_argument("out", type=Path)
    a.add_argument("--seeds", nargs="+", type=int, default=[277, 815, 3])
    a.add_argument("--workers", type=int, default=1, choices=(1, 2))
    a.add_argument("--destination", choices=["盘", "盒"])
    a.add_argument("--pause", action="store_true")
    a.add_argument(
        "--brain", action="store_true", help="use existing Orin Qwen for movement plans"
    )
    a.add_argument(
        "--recover",
        action="store_true",
        help="one bounded retry after a known simulation failure",
    )
    a.add_argument("--mode", choices=["base", "trial", "active"], default="base")
    a.add_argument("--tag", default="run")
    a.add_argument("--budget", type=int, choices=range(1, 8), default=7)
    args = a.parse_args()
    root = args.out
    root.mkdir(parents=True, exist_ok=True)
    db = root / "jobs.db"
    j = Journal(db)
    m = Memory(
        db,
        "/".join(
            [
                platform.node(),
                demo.mj.__version__,
                os.getenv("CROWD_HEAD", "default"),
                "brain-v1" if args.brain else "replay-v1",
            ]
        ),
    )
    v = {"base": 0, "active": None}.get(args.mode)
    if args.mode == "trial":
        v = m.freeze()
    pool = BranchPool(args.workers)
    backend = None
    try:
        if args.brain:
            demo.guard()
            backend = demo.Brain()

        def planner(req):
            if "仅观察" in req["text"]:
                return "观"
            return (backend or demo.replay)(req)

        for seed in args.seeds:
            key = f"{args.tag}-{seed}"
            failed = set() if args.recover else None
            for attempt in range(1 + int(args.recover)):
                r = chain(
                    demo,
                    j,
                    key,
                    demo.order(seed, "持"),
                    m,
                    pool,
                    v,
                    args.budget,
                    args.pause,
                    destination=args.destination,
                    planner=planner,
                    failed=failed,
                )
                r.update(
                    key=key,
                    version=v,
                    workers=args.workers,
                    attempt=attempt,
                    brain=args.brain,
                )
                print(
                    key,
                    r["states"],
                    r["attempts"],
                    r["seconds"],
                    r["stats"],
                    flush=True,
                )
                with (root / "runs.jsonl").open("a", encoding="utf8") as f:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                if r.get("stage") not in ("grasp", "transfer_failed") or (
                    r["stage"] == "grasp" and not failed
                ):
                    break
    finally:
        if backend:
            backend.close()
        pool.close()
        j.close()


if __name__ == "__main__":
    main()
