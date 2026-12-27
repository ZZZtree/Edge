"""Edge cases for fused RGB-D filtering and streaming contact audit."""

from . import demo
import raw_pose as raw
from brain_trial import AuditWindow
import numpy as np


def main():
    rng = np.random.default_rng(144)
    hsv = rng.integers(0, 256, size=(97, 130, 3), dtype=np.uint8)
    hsv[:, :, 0] %= 180
    z = rng.choice(
        np.array([0.1, 0.1001, 1.799, 1.8, np.nan, 0.0, 0.65], dtype=np.float32),
        hsv.shape[:2],
    )
    h, s, v = raw.cv2.split(hsv)
    for ref in range(180):
        distance = abs((h.astype(int) - ref + 90) % 180 - 90)
        ref_xy = np.where(
            (distance <= 8) & (s > 85) & (v > 40) & (z > 0.10) & (z < 1.8)
        )
        for tile in (False, True):
            y, x = raw._pixels(hsv, z, ref, tile)
            np.testing.assert_array_equal(ref_xy[0], y)
            np.testing.assert_array_equal(ref_xy[1], x)
    for bad in (-1, 0, 100, 499):
        window = AuditWindow()
        rows = []
        for i in range(500):
            row = (i % 47 != 0, i == bad, [0, 0, 100])
            rows.append(row)
            window.append(row)
            forbidden, tail = window.summary()
            assert forbidden == any(a[1] for a in rows)
            assert list(tail) == rows[-42:]
    print("PASS: 360 pixel comparisons, 2000 streaming audit snapshots")


if __name__ == "__main__":
    main()
