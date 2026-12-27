"""Deterministic fault injection plus real dual-hand MuJoCo dispatch."""

from .engine import Engine, Order
from .plugins import dispatch
from .skills import registry, Node
from threading import Event
from time import sleep
import json
from pathlib import Path


def check():
    r = registry()
    a = Node("left", "点", side="l")
    b = Node("right", "合")
    from dataclasses import replace

    result = {}
    for shared in (False, True):
        group = [replace(n, extra=("zone:1",) if shared else ()) for n in (a, b)]
        v = dispatch(group + [Node("release", "开", ("left", "right"))])
        assert all(x == "done" for x in v["status"].values())
        assert len(v["events"][0][1]) == (1 if shared else 2)
        result["shared" if shared else "independent"] = v
    rejected = 0
    for fn in (
        lambda: r.graph([replace(a, deps=("right",)), replace(b, deps=("left",))]),
        lambda: r.compile("近降捏右", "右"),
        lambda: r.compile("近降握升持", "盘"),
        lambda: r.graph([Node("x", "?")]),
        lambda: dispatch([Node("q", "关", target=(0,))]),
        lambda: r.graph([replace(a, deps=("missing",))]),
    ):
        try:
            fn()
        except ValueError:
            rejected += 1
    assert rejected == 6
    result["rejections"] = rejected
    x = dispatch([a, Node("next", "合", ("left",))], deadline=0.001)
    assert x["status"] == {"left": "deadline", "next": "blocked"}
    result["dependency"] = x
    order = Order(277, "抓取", 32, "持")
    ok = lambda c: dict(ok=True, stage="done")
    plan = lambda req: "近降握升持"
    for phase in ("planning", "close"):
        entered, go = Event(), Event()

        def wait():
            entered.set()
            assert go.wait(4)

        def think(req):
            if phase == "planning":
                wait()
            return plan(req)

        def act(c):
            c.phase("close")
            if phase == "close":
                wait()
            c.check()
            return ok(c)

        e = Engine(think, act)
        sub = e.subscribe(1)
        first = e.submit(order)
        assert entered.wait(5)
        second = e.submit(order)
        last = e.submit(order, True)
        go.set()
        got = [f.result(6)["status"] for f in (first, second, last)]
        e.close()
        assert (
            got == ["cancelled", "cancelled", "done"] and sub.get()["status"] == "done"
        )
        result[phase] = got
    seen = []

    def fail(c):
        seen.append(c.hand)
        return (
            dict(ok=False, stage="grasp", trace=[dict(reason="not_lifted")])
            if c.hand == "A"
            else ok(c)
        )

    e = Engine(lambda req: "近降捏升持" if "预演" in req["text"] else plan(req), fail)
    assert e.submit(order).result(5)["status"] == "done" and seen == ["A", "B"]
    assert e.submit(replace(order, timeout=0)).result(5)["status"] == "deadline"
    e.close()
    result["injected_grip_retry"] = seen
    return result


if __name__ == "__main__":
    out = check()
    Path(__file__).with_name("checks.json").write_text(
        json.dumps(out, indent=2), "utf8"
    )
    print(out)
