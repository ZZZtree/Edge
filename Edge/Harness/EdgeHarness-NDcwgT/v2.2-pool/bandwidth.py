"""Single-pass marker feedback for the fixed third-person RGB stream."""

import ctypes as C
from pathlib import Path
import numpy as np

_counts = C.CDLL(str(Path(__file__).resolve().parent / "load/marker.so")).marker_counts
_counts.argtypes = [C.c_void_p, C.POINTER(C.c_int), C.POINTER(C.c_int)]
_counts.restype = C.c_int


def marker(img):
    if (
        img.shape != (540, 800, 3)
        or img.dtype != np.uint8
        or not img.flags.c_contiguous
    ):
        raise ValueError("expected contiguous RGB8 overview")
    y, x = C.c_int(), C.c_int()
    n = _counts(img.ctypes.data, C.byref(y), C.byref(x))
    return y.value / n - 0.52 * x.value if n else None
