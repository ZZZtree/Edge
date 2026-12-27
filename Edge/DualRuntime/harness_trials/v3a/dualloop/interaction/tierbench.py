"""Compare same-world resets in a balanced order. No real actuator."""

import csv, sys, time, resource, os
from .scheduled import Scheduled
from .runtime3d import Interaction3D
from .scene import Scene
from ..tiers import Epoch, clock
import numpy as np


def rss():
    with open("/proc/self/status") as f:
        return int(next(x for x in f if x.startswith("VmRSS:")).split()[1])


def main(n, out):
    s = Scene()
    base = Interaction3D(True)
    paths = {
        "resident": None,
        "pool": Scheduled(),
        "fast": Scheduled(fast=True),
        "fixed": Scheduled(1, True),
        "adaptive": Scheduled(2, True),
    }
    keys = list(paths)
    try:
        s.reset(10)
        base.simulate_pull(s)
        with open(out + ".csv", "x", newline="") as f:
            w = None
            for i in range(n):
                seed = 95000 + i
                case = ["plain", "short", "combined", "jitter", "occlusion"][
                    (i // 3) % 5
                ]
                order = keys[i % 5 :] + keys[: i % 5]
                if (i // 5) % 2:
                    order = order[::-1]
                for key in order:
                    obj = paths[key]
                    s.reset(seed, stress=False if case == "plain" else case)
                    if obj:
                        pool = obj.pool
                        pool.stats.clear()
                        # Controlled eviction between trials, separate from resident suite.
                        if i >= n // 2:
                            pool.trim(0)
                    ctx = Epoch(str(seed), "live", "pull", 0, 1, ())
                    cpu = time.process_time_ns()
                    t = clock()
                    status = obj.run(s, ctx) if obj else base.simulate_pull(s)["status"]
                    ms = (clock() - t) / 1e6
                    row = dict(
                        seed=seed,
                        case=case,
                        mode=key,
                        pressure=int(i >= n // 2),
                        status=status,
                        ms=ms,
                        cpu_ms=(time.process_time_ns() - cpu) / 1e6,
                        wait_ms=obj.wait / 1e6 if obj else 0,
                        pose=repr(s.d.qpos.tolist()),
                        rss_kb=rss(),
                        budget_bytes=pool.used if obj else "",
                        reason=obj.reason if obj else "",
                    )
                    for k in (
                        "reserved",
                        "prepared",
                        "discard",
                        "foreground",
                        "warm",
                        "fallback",
                    ):
                        row[k] = pool.stats[k] if obj else 0
                    if w is None:
                        w = csv.DictWriter(f, fieldnames=list(row))
                        w.writeheader()
                    w.writerow(row)
                f.flush()
                if i % 10 == 0:
                    print(i, flush=True)
    finally:
        for p in paths.values():
            if p:
                p.pool.close()
        s.r.close()


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2])
