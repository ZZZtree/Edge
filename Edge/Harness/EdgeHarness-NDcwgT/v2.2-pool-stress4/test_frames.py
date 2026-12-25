"""Check cross-process file locks and bit-exact GPU resizing against the Qt path."""

import tempfile, fcntl, subprocess, struct
from pathlib import Path
from bench import RGBPool, QImage, Qt, np

with tempfile.TemporaryDirectory(dir="/dev/shm") as tmp:
    path = Path(tmp)
    pool = RGBPool(path)
    data = bytearray()
    rng = np.random.default_rng(20261218)
    for index in range(3):
        arr = rng.integers(0, 256, (540, 800, 3), dtype=np.uint8)
        assert pool.write(index + 1, arr)
        img = QImage(arr.data, 800, 540, 2400, QImage.Format_RGB888).copy()
        f = (
            img.scaled(640, 640, Qt.IgnoreAspectRatio, Qt.FastTransformation)
            .rgbSwapped()
            .convertToFormat(QImage.Format_RGB888)
        )
        data.extend(arr.tobytes())
        data.extend(f.constBits().asstring(f.byteCount()))
    handles = [open(path / f"slot{i}", "rb") for i in range(3)]
    for h in handles:
        fcntl.flock(h, fcntl.LOCK_SH)
    assert not pool.write(4, arr)
    handles[0].close()
    assert pool.write(4, arr)
    with open(path / "slot0", "rb") as h:
        h.seek(pool.bytes)
        assert struct.unpack("i", h.read(4))[0] == 4
    for h in handles:
        h.close()
    pool.close()
    print("PASS frame contention, backpressure, recovery")
    subprocess.run(["load/test_pixels"], input=data, check=True)
