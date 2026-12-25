"""Isolated broker tests. No GPU, model, or simulated robot required."""

import sys, tempfile, time, concurrent.futures, statistics
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v23"))
from broker import Broker, listen
from client import call
from goals import goal, parse

initial = ((), (2,), (0,), (1,))
stack = "\u4ece\u4e0b\u5230\u4e0a\u8336\u53f6\u5496\u5561\u9ea6\u7247"
flat = "\u5e73\u94fa"


def wait(b):
    for _ in range(100):
        with b.cv:
            if not b.dirty:
                return
        time.sleep(0.005)
    raise TimeoutError()


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "a"
    root.mkdir()
    b = Broker(root, initial)
    srv = listen(b)
    try:
        assert call(str(root), "pause")["ok"]
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            rows = list(
                ex.map(
                    lambda i: call(str(root), "add", flat if i % 2 else stack),
                    range(32),
                )
            )
        assert sorted(x["id"] for x in rows) == list(range(1, 33))
        assert "error" in call(str(root), "add", stack)
        assert "error" in call(str(root), "shutdown")
        for i in range(1, 33):
            b.request("cancel", str(i))
        assert len(b.done) == 16 and not b.q
        assert b.request("history", "a", "1")["events"][0][1] == "cancelled"
        print(
            "32 unique IDs, overflow explicitly rejected; median socket ms",
            statistics.median(x["roundtrip_ms"] for x in rows),
        )
        b.request("resume")
        idx = b.request("add", stack)["id"]
        first = b.take(lambda: initial)
        b.request("modify", str(idx), flat)
        wait(b)
        assert b.q[0]["cached"][0] == first["next"]
        b.commit(first["next"], True, 7)
        assert b.depth == 2
        second = b.take(lambda: first["next"])
        assert goal(second["next"], parse(flat))
        b.commit(second["next"], True, 5)
        assert b.depth == 3 and b.completed(idx)
        print("active edit, pressure reduction, recovery OK")
        i = b.request("add", stack)["id"]
        job = b.take(lambda: second["next"])
        j = b.request("add", flat, str(i))["id"]
        b.request("cancel", str(i))
        b.commit(job["next"], True)
        assert not b.q and not b.completed(i) and not b.completed(j)
        print("cancel current and invalidate dependents OK")
        i = b.request("add", stack)["id"]
        j = b.request("priority", flat)["id"]
        assert b.q[0]["id"] == j
        wait(b)
        job = b.take(lambda: first["next"])
        b.commit(first["next"], False)
        assert b.paused and not b.completed(j)
        print("priority, failed verification pause OK")
    finally:
        srv.shutdown()
        srv.server_close()
        b.close()
    b = Broker(Path(tmp) / "b", initial)
    try:
        b.request("repeat", "a", str(idx))
        assert b.q[0]["text"] == flat and b.state == initial
        print("cross-session goal recall without stale pose OK")
    finally:
        b.close()
    b = Broker(Path(tmp) / "c", initial)
    try:
        b.request("add", stack)
        wait(b)
        cached = b.q[0]["cached"][0]
        actual = ((0,), (2,), (), (1,))
        assert actual != cached
        dispatch = b.take(lambda: actual)
        assert dispatch["base"] == actual and dispatch["job"][1] == 0
        print("stale source rejected, replanned from actual OK")
    finally:
        b.close()
