"""Sim-only learned region selection and short-horizon RGB servo."""

import os

os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")
import torch
from torch import nn
import numpy as np
from .policy import proposals, features, baseline


def detect(images, rotation=None, *, fast=False):
    cache = {} if fast else None
    if len(images) != 3:
        return []
    # Pair of fixed lateral cameras is the fallback if the third view disagrees.
    for views in (images, images[:2]):
        items = proposals(
            views,
            rotations=rotation,
            saturation=True,
            shape_features=True,
            edge_fallback=True,
            frame_cache=cache,
        )
        if items:
            return items
    return []


class Region(nn.Sequential):
    def __init__(self):
        super().__init__(
            nn.Linear(7, 24), nn.SiLU(), nn.Linear(24, 16), nn.SiLU(), nn.Linear(16, 1)
        )

    @torch.no_grad()
    def choose(self, items, intent):
        return int(self(torch.tensor(features(items, intent))).argmax())


class Direction(nn.Sequential):
    """Predict the next unit chord using a history of measured 3D chords."""

    def __init__(self):
        super().__init__(
            nn.Linear(12, 48), nn.SiLU(), nn.Linear(48, 48), nn.SiLU(), nn.Linear(48, 3)
        )

    @torch.no_grad()
    def predict(self, pts):
        d = np.diff(pts, axis=0)[-4:] / 0.0275
        x = np.pad(d, ((4 - len(d), 0), (0, 0))).astype(np.float32)
        return unit(self(torch.tensor(x.ravel())).numpy())


def unit(v):
    return v / max(np.linalg.norm(v), 1e-7)


def geometric(pts):
    # Estimate signed curvature in the plane spanned by X and the YZ chord.
    x, y, z = pts[-1] - pts[0]
    travel = np.hypot(y, z)
    axis = unit(np.array([0.0, y, z]))
    angle = 2 * np.arctan2(-x, travel)
    k = -2 * x / max(x * x + travel**2, 0.0001)
    if len(pts) == 2:
        angle = 0.0
    else:
        angle += 0.01375 * k
    return axis * np.cos(angle) - np.array([np.sin(angle), 0.0, 0.0])


def servo(p, idx, images, drive, network=None, rotation=None, *, fast=False):
    direction = np.array([0.0, -1.0, 0.0])
    points = [p]
    command = p + np.array([0, 0.007, 0])
    worst = 0
    for t in range(8):
        end = command + 0.0275 * direction
        worst = max(worst, drive(np.linspace(command, end, 73)))
        if worst > 0.033:
            return "tracking", worst, t + 1
        if t == 7:
            break
        candidates = detect(images(), rotation, fast=fast)
        # After four short probes, extrapolate the fitted plane and curvature
        # over the remaining 11 cm. Stop on a consistent large discrepancy.
        if t >= 4:
            if (
                candidates
                and min(np.linalg.norm(c[0] - end) for c in candidates) > 0.06
            ):
                return "ambiguous", worst, t + 1
            angle += k * 0.0275
            direction = axis * np.cos(angle) - np.array([np.sin(angle), 0.0, 0.0])
            command = end
            continue
        if not candidates:
            return "vision_lost", worst, t + 1
        pos = min((c[0] for c in candidates), key=lambda q: np.linalg.norm(q - end))
        delta = pos - points[-1]
        if not 0.005 < np.linalg.norm(delta) < 0.06:
            return "ambiguous", worst, t + 1
        points.append(pos)
        prior = geometric(points)
        direction = prior if network is None else network.predict(points)
        # Blend from the last commanded point to avoid a discontinuity.
        command = end
        direction = unit(direction + (pos + [0, 0.007, 0] - end) * 0.5 / 0.0275)
        if t == 3:
            x, y, z = pos - p
            k = -2 * x / max(x * x + y * y + z * z, 0.0001)
            axis = unit(np.array([0.0, y, z]))
            angle = 2 * np.arctan2(-x, np.hypot(y, z)) + 0.01375 * k
            if abs(k) < 0.8:
                k = angle = 0.0
            direction = axis * np.cos(angle) - np.array([np.sin(angle), 0.0, 0.0])
    return "ok", worst, 8
