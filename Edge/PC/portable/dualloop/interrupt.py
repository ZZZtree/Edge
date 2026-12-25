"""Exercise revision changes inside the real physics loop, with a scripted planner."""

from dualloop.demo import *
from dataclasses import replace
from threading import Event


def main():
    engine = Engine(replay, execute)
    q = engine.subscribe()
    old = engine.submit(order(277))
    try:
        while True:
            event = q.get(timeout=30)
            if event.get("name") == "close":
                break
            if event["event"] == "result":
                raise AssertionError(event)
        new = engine.submit(order(815), replace_old=True)
        rows = [old.result(60), new.result(60)]
    finally:
        engine.close()
    out = {"rows": rows, "events": engine.events}
    (P / "interrupt.json").write_text(
        json.dumps(out, default=float, ensure_ascii=False, indent=1), "utf8"
    )
    assert [r["status"] for r in rows] == ["cancelled", "done"], rows
    assert not any(
        e.get("name") in ("lift", "carry") and e["id"] == 1 for e in engine.events
    )
    print(
        [
            (e["id"], e["event"], e["ms"])
            for e in engine.events
            if e["event"] in ("cancel", "result")
        ]
    )


if __name__ == "__main__":
    main()
