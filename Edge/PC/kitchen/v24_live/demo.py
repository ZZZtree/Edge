from client import call
from pathlib import Path
import sys, time

name = sys.argv[1]


def ask(*args):
    d = call(name, *args)
    assert "error" not in d, d
    if args[0] != "status":
        print(args[0], d, flush=True)
    return d


def wait(fn):
    for _ in range(900):
        if (Path("v24") / name / "control.sock").exists():
            d = ask("status")
            if fn(d):
                return d
        time.sleep(0.15)
    raise TimeoutError()


wait(lambda d: not d["queue"])
stack = "\u4ece\u4e0b\u5230\u4e0a\u8336\u53f6\u5496\u5561\u9ea6\u7247"
flat = "\u5e73\u94fa"
ask("add", stack)
wait(lambda d: d["active"])
time.sleep(1)
ask("add", stack, "1")
ask("modify", "2", flat)
ask("add", stack, "2")
ask("add", flat, "3")
ask("cancel", "3")
ask("pause")
d = wait(lambda d: d["version"] == 1)
assert d["paused"] and not d["active"] and len(d["queue"]) == 2, d
ask("resume")
d = wait(lambda d: not d["queue"] or d["paused"])
print(d, flush=True)
assert d["version"] == 4 and not d["paused"]
ask("shutdown")
