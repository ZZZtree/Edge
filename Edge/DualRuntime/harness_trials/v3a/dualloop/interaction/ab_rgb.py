"""Paired AB/BA for the production simulator adapter with geometric default."""

from .runtime3d import Interaction3D
from .scene import Scene
import time, csv, sys


def run(out):
    s = Scene()
    paths = [Interaction3D(fast_rgb=f) for f in (False, True)]
    try:
        for p in paths:
            s.reset(507)
            p.simulate_pull(s)
        with open(out, "x", newline="") as f:
            w = csv.writer(f)
            w.writerow(["seed", "case", "fast", "ms", "cpu_ms", "result", "qpos"])
            for i in range(90):
                seed = 105000 + i
                case = ["plain", "short", "combined", "jitter", "occlusion"][
                    (i // 3) % 5
                ]
                for k in [i % 2, 1 - i % 2]:
                    s.reset(seed, stress=False if case == "plain" else case)
                    start = time.monotonic_ns()
                    cpu = time.process_time_ns()
                    r = paths[k].simulate_pull(s)
                    w.writerow(
                        [
                            seed,
                            case,
                            k,
                            (time.monotonic_ns() - start) / 1e6,
                            (time.process_time_ns() - cpu) / 1e6,
                            repr(r),
                            repr(s.d.qpos.tolist()),
                        ]
                    )
                f.flush()
    finally:
        s.r.close()


if __name__ == "__main__":
    run(sys.argv[1])
