"""Measure verified dependency waves on the existing Engine and Journal.
Action duration is injected. No robot is connected."""

import time, json, argparse, threading
from pathlib import Path
from . import demo
from .journey import Journal

clock = time.monotonic


def graph(kind, n):
    width = {"independent": n, "mixed": 3, "chain": 1}[kind]
    return {
        str(i): {
            "deps": [
                str(p)
                for p in range(i // width * width - width, i // width * width)
                if p >= 0
            ]
        }
        for i in range(n)
    }


def run(root, kind, n, window, trial, orders, planner, delay, fail=-1):
    spec = graph(kind, n)
    key = f"{kind}-{n}-{window}-{trial}-{fail}"
    j = Journal(root / "runs.db")
    state = {}
    pending = {}
    done = set()
    seen = set()
    violated = []
    db = []

    def execute(c):
        i = pending[c.order.seed]
        if not db:
            db.append(Journal(root / "runs.db"))
        w = db[0]
        rev, ready = w.ready(key)
        if i not in ready or i in seen or not set(spec[i]["deps"]) <= done:
            violated.append(i)
            raise RuntimeError("dependency or duplicate")
        seen.add(i)
        rev = w.start(key, rev, i)
        state[i]["start"] = clock()
        c.phase("approach")
        time.sleep(delay * 0.50)
        c.phase("descend")
        time.sleep(delay * 0.10)
        c.phase("close")
        time.sleep(delay * 0.10)
        c.phase("lift")
        time.sleep(delay * 0.30)
        c.check()
        state[i]["end"] = clock()
        ok = int(i) != fail
        w.finish(key, rev, i, ok, {"simulated": True}, world=[0.123] * 800)
        if ok:
            done.add(i)
        state[i]["commit"] = clock()
        return dict(ok=ok, stage="done" if ok else "injected")

    e = demo.Engine(planner, execute, on_motion_close=lambda: db and db.pop().close())
    t = clock()
    try:
        j.plan(key, 0, spec)
        while True:
            rev, ready = j.ready(key)
            if not ready:
                break
            futures = []

            def collect(i, f):
                r = f.result(130)
                assert r["status"] == ("failed" if int(i) == fail else "done"), r
                state[i]["id"] = r["id"]

            for i in ready:
                if len(futures) >= window:
                    collect(*futures.pop(0))
                pending[orders[int(i)].seed] = i
                state[i] = {"submit": clock()}
                futures.append((i, e.submit(orders[int(i)])))
            for i, f in futures:
                collect(i, f)
        elapsed = clock() - t
        assert not violated
        expected = set()
        for i in spec:
            if set(spec[i]["deps"]) <= expected and int(i) != fail:
                expected.add(i)
        assert expected == done
    finally:
        e.close()
        j.close()
    event = {(a["id"], a["event"]): e.start + a["ms"] * 0.001 for a in e.events}
    motion = overlap = gaps = wait = 0.0
    lat = []
    for i, x in state.items():
        a = x["id"]
        x["plan"] = event[a, "planning"]
        x["ready"] = event[a, "ready"]
        motion += x["end"] - x["start"]
        lat.append(x["commit"] - x["submit"])
        for p in spec[i]["deps"]:
            assert state[p]["commit"] <= x["submit"]
        overlap += sum(
            max(0, min(x["ready"], v["end"]) - max(x["plan"], v["start"]))
            for v in state.values()
        )
    end = t
    for x in state.values():
        gaps += x["start"] - end
        wait += max(0, x["ready"] - end)
        end = x["end"]
    row = dict(
        key=key,
        kind=kind,
        n=n,
        trial=trial,
        window=window,
        fail=fail,
        elapsed=elapsed,
        executor_gap=gaps,
        plan_wait=wait,
        overlap=overlap,
        execution=motion,
        done=len(done),
        blocked=sorted(set(spec) - seen),
        p95=sorted(lat)[int(0.95 * len(lat) - 1e-8)],
        state=state,
        events=e.events,
    )
    with (root / "records.jsonl").open("a", encoding="utf8") as f:
        print(json.dumps(row, ensure_ascii=False), file=f)
    print(key, round(elapsed, 3), len(done), row["blocked"], flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("output", type=Path)
    a.add_argument("--repeat", type=int, default=3)
    a.add_argument("--n", type=int, default=12)
    a.add_argument("--brain", action="store_true")
    args = a.parse_args()
    root = args.output
    root.mkdir(parents=True, exist_ok=False)
    n = args.n
    assert n % 3 == 0 and n >= 6
    orders = [demo.order(1100 + i, "持") for i in range(n)]

    def mock(req):
        time.sleep(0.035)
        return demo.replay(req)

    planner = demo.Brain() if args.brain else mock
    try:
        configs = [
            (k, w)
            for k, w in [
                ("independent", 1),
                ("independent", 3),
                ("mixed", 3),
                ("chain", 3),
            ]
        ]
        if args.brain:
            from .skills import registry

            planner(registry().prompt("停止", 19))
        for trial in range(args.repeat):
            for kind, w in configs[:: 1 if trial % 2 == 0 else -1]:
                demo.guard()
                run(
                    root,
                    kind,
                    n,
                    w,
                    trial,
                    orders,
                    planner,
                    1.1 if args.brain else 0.06,
                )
        if not args.brain:
            for kind in ["independent", "mixed", "chain"]:
                run(root, kind, n, 3, 0, orders, mock, 0.06, 1)
    finally:
        if args.brain:
            planner.close()


if __name__ == "__main__":
    main()
