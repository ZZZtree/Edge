"""Validate that direct publishing and fused feedback preserve camera semantics."""

from bench import RGBPool
from adaptive import TableRobot, marker as baseline
from camera import Camera
from bandwidth import marker
from pathlib import Path
import numpy as np
import fcntl, time, tempfile, struct


def test():
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        root = Path(d)
        ring = RGBPool(root)
        robot = TableRobot()
        camera = Camera(robot)
        try:
            for i in range(3):
                robot.scene_id = i
                robot.reset()
                ref = camera.render()
                a = ring.render(i + 1, camera, 123 + i)
                assert np.array_equal(ref, a) and marker(a) == baseline(ref)
                buff = ring.slots[(i + 1) % 3][1]
                assert struct.unpack_from("i4xq", buff, ring.bytes) == (i + 1, 123 + i)
                del a
            handles = [open(root / f"slot{i}", "rb") for i in range(3)]
            for f in handles:
                fcntl.flock(f, fcntl.LOCK_SH)
            assert ring.render(4, camera, 126) is None
            handles[0].close()
            a = ring.render(4, camera, 126)
            assert a is not None and np.array_equal(a, ref)
            del a
            for f in handles:
                f.close()
        finally:
            camera.close()
            ring.close()
    print("PASS equal RGB bytes, timestamps, contention and recovery")
    rng = np.random.default_rng(13)
    samples = [
        rng.integers(0, 256, size=(540, 800, 3), dtype=np.uint8) for _ in range(12)
    ]
    samples += [np.zeros_like(ref), ref]
    for j in range(0, 96):
        # Exercise thresholds in both reference comparisons.
        img = np.zeros_like(ref)
        img[100:211, 70:240] = [
            min(255, max(111, round(2.7 * j) + 1)),
            j,
            min(59, int(j / 1.4)),
        ]
        assert marker(img) == baseline(img)
    for img in samples:
        assert marker(img) == baseline(img)
    for name, call in [("numpy", baseline), ("fused", marker)]:
        times = []
        for i in range(120):
            img = samples[i % len(samples)]
            start = time.monotonic_ns()
            call(img)
            times.append((time.monotonic_ns() - start) / 1e6)
        print(name, "median ms", np.median(times), "p99 ms", np.percentile(times, 99))
    print("PASS 110 additional feedback images")


if __name__ == "__main__":
    test()
