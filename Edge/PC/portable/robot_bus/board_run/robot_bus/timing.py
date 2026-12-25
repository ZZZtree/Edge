import motion_test as m
from motion.runtime import stream, Reject
import numpy as np, json, time
from pathlib import Path
from brain_stack import decode, match

p = Path("robot_bus")
m.test()
(p / "motion.json").write_text(json.dumps(m.report, indent=2))
rows = list(map(json.loads, Path("results/brain3/language.jsonl").open()))
print("language", len(rows), sum(match(decode(x["raw"]), x["goal"]) for x in rows))
path = np.arange(1000)
rev = 0
g = stream(path, lambda: rev)
next(g)
rev += 1
try:
    next(g)
    raise AssertionError
except Reject:
    print("version rejected")
for flag in [False, True, True, False]:
    t = time.perf_counter()
    last = t
    wait = 0
    for j, v in enumerate(stream(path, lambda: rev, 50, flag, 0.15)):
        wait += time.perf_counter() - last
        assert np.array_equal(v, path[j * 50 : (j + 1) * 50])
        start = time.perf_counter()
        for k in range(1, 51):
            time.sleep(max(0, start + k * 0.01 - time.perf_counter()))
        last = time.perf_counter()
    print("chunk", flag, last - t, wait, flush=True)
