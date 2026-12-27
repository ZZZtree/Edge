"""One simulation world, one writer. Hold a conflicting lease, then free it."""

from .prbf import PolicyRuntime
from .telemetry import Telemetry


def exercise(demo, flags, out, index):
    sink = Telemetry(out / f"world_{index}.events.jsonl")
    policy = PolicyRuntime.build(flags, telemetry=sink)
    worlds = []
    rows = []

    def execute(c):
        if not worlds:
            b = demo.World(*demo.sample(815)[:3])
            b.vision = "raw"
            b.remember = True
            worlds.append(b)
        b = worlds[0]
        # A failed or blocked motion never commits its preview. For the
        # disabled baseline discard the conflicting probe on purpose.
        b.commit_preview = c.id == 3
        before = float(b.d.time)
        r = demo.run_one(b, demo.actions[c.goal], "new", c)
        rows.append(
            dict(
                id=c.id,
                stage=r["stage"],
                ok=r["ok"],
                admission=r.get("admission"),
                attempts=len(r["trace"]),
                before=before,
                after=float(b.d.time),
            )
        )
        if c.id == 3 and r["ok"]:
            # Check the committed state through fresh visual observations.
            final = b.observe(b.d)
            rows[-1]["visible_after"] = final is not None
            rows[-1]["committed"] = float(b.d.time) > before
        if c.id == 3:
            b.close()
        return r

    e = demo.Engine(demo.replay, execute, policy=policy, telemetry=sink)
    try:
        e.submit(demo.order(815, "观")).result(60)
        acquired, _ = policy.leases.acquire_all("other", ("table",))
        if not acquired:
            raise RuntimeError("fixture lease unavailable")
        try:
            e.submit(demo.order(815)).result(90)
        finally:
            policy.leases.release("other")
        e.submit(demo.order(815)).result(90)
    finally:
        e.close()
        sink.close()
    if len(rows) != 3 or not rows[0]["ok"] or not rows[2].get("committed"):
        raise RuntimeError(rows)
    if flags.body and not flags.shadow:
        assert rows[1]["admission"] == "WAIT" and not rows[1]["attempts"]
    assert not policy.leases.snapshot()["owners"]
    return rows
