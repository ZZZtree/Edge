"""Board benchmark, independent arms, identical commanded excursions."""

from motion.runtime import *
import time, sys, json, threading, queue, os, resource
from pathlib import Path
from monitor import sample


class Runner(Runtime):
    def playback(self, path, **kwargs):
        return super().playback(path, overlap=self.mode in ("full","serial_db","native_db"), delay=0 if self.mode.startswith("native") else 0.003)

    def plan(self, r, q):
        if self.mode != "full":
            self.cache.clear()
        return super().plan(r, q)


def bench(mode):
    a = Runner()
    a.mode = mode
    tasks = [Request(s, "joint", s, (0, -0.7, 0, 0, 0, 0, 0)) for s in "lr"]
    tasks.extend(
        Request(s + "back", "joint", s, (0,) * 7, deps=("l", "r")) for s in "lr"
    )
    stop = threading.Event()
    send = queue.Queue()
    start = clock()
    th = threading.Thread(target=sample, args=(start, stop, send, os.getpid()))
    th.start()
    base = time.process_time()
    try:
        if mode == "direct":
            for r in tasks:
                end = a.joint(r, a.command)
                p = np.vstack([smooth(a.command, end), np.tile(end, (250, 1))])
                for q in p:
                    a.step(a.d, q)
                a.command = end
        else:
            result = a.run(tasks, parallel=mode in ("full","parallel_single","native_db","native_single"))
            assert set(result["status"].values()) == {"done"}
        wall = clock() - start
        cpu = time.process_time() - base
    finally:
        stop.set()
        th.join()
    samples = send.get(timeout=3)
    bounds = [0] + [(a[0] + b[0]) / 2 for a, b in zip(samples, samples[1:])] + [wall]
    energy = sum(
        (e - b) * sum(row[1:4]) for row, b, e in zip(samples, bounds, bounds[1:])
    )
    err = float(max(abs(a.d.qpos - a.a.home)))
    assert err < 0.005 and not a.a.contacts(a.d)
    return dict(
        mode=mode,
        sim=a.d.time,
        elapsed=wall,
        cpu=cpu,
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        energy=energy,
        watts=energy / wall,
        err=err,
        readings=samples,
    )


if __name__ == "__main__":
    print(json.dumps(bench(sys.argv[1])))


