"""Inference only consumes RGB, known rig calibration, task intent and feature history."""

import numpy as np
import cv2
import torch
from torch import nn
from .scene import CAMS, W, H, F


def proposals(
    frames,
    *,
    rotations=None,
    saturation=False,
    shape_features=False,
    edge_fallback=False,
    frame_cache=None,
):
    views = []
    for view, im in enumerate(frames):
        # Scoped to one detect() call. A fallback never reuses an older frame.
        if frame_cache is not None and view in frame_cache:
            views.append(frame_cache[view])
            continue
        if frame_cache is None or not saturation:
            r, g, b = cv2.split(im)
            mask = ((r > 65) & (r.astype(float) > 1.65 * g) & (r > 1.8 * b)).astype("uint8")
        if saturation:
            hsv = cv2.cvtColor(im, cv2.COLOR_RGB2HSV)
            mask = ((hsv[:, :, 1] > 145) & (hsv[:, :, 2] > 65)).astype("uint8")
            if edge_fallback and not mask.any():
                neutral = (hsv[:, :, 1] < 9) & (hsv[:, :, 2] > 35)
                if 40 < neutral.sum() < 0.08 * neutral.size:
                    mask = neutral.astype("uint8")
            if edge_fallback and not mask.any():
                edges = cv2.Canny(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY), 24, 60)
                edges = cv2.morphologyEx(
                    edges, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)
                )
                contours, _ = cv2.findContours(
                    edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE
                )
                for c in contours:
                    x0, y0, w0, h0 = cv2.boundingRect(c)
                    if (
                        0 < x0 < W - w0
                        and 0 < y0 < H - h0
                        and 24 < cv2.contourArea(c) < 1800
                    ):
                        cv2.drawContours(mask, [c], 0, 1, -1)
        n, labels, stats, centers = cv2.connectedComponentsWithStats(mask)
        found = []
        for j in range(1, n):
            if stats[j, 4] < 20:
                continue
            if frame_cache is None:
                v, u = np.where(labels == j)
            else:
                x0,y0,w0,h0 = stats[j,:4]
                v,u = np.where(labels[y0:y0+h0,x0:x0+w0] == j)
                v += y0
                u += x0
            a, b = np.sqrt(np.linalg.eigvalsh(np.cov([u, v])))
            feat = [a / b, a / 10, b / 20, len(u) / 400]
            if shape_features:
                pts = np.column_stack((u, v)).astype("float32")
                w, h = cv2.minAreaRect(pts)[1]
                feat.extend(
                    [len(u) / ((w + 1) * (h + 1)), len(u) / (12 * a * b + 1e-6)]
                )
            found.append((centers[j], np.array(feat)))
        if len(found) != 2:
            return []
        views.append(sorted(found, key=lambda item: item[0][0]))
        if frame_cache is not None:
            frame_cache[view] = views[-1]
    result = []
    for matches in zip(*views):
        A = []
        y = []
        for idx, ((uv, _), cam) in enumerate(zip(matches, CAMS)):
            ray = np.array([uv[0] + 0.5 - W / 2, F, H / 2 - uv[1] - 0.5])
            if rotations is not None:
                ray = rotations[idx] @ np.array([ray[0], ray[2], -F])
            proj = np.eye(3) - np.outer(ray, ray) / (ray @ ray)
            A.extend(proj)
            y.extend(proj @ cam)
        point = np.linalg.lstsq(A, y, rcond=None)[0]
        if np.linalg.norm(np.array(A) @ point - y) > 0.023:
            return []
        result.append((point, np.mean([q[1] for q in matches], axis=0)))
    return result


def features(items, intent):
    return np.array([np.r_[v, intent] for p, v in items], np.float32)


def track(start, mid, end):
    return np.r_[(mid - start) * 40, (end - start) * 20].astype("float32")


def baseline(items, intent, method):
    # width/height-independent compactness heuristic
    return (
        int(np.argmax([(1 if intent else -1) * v[0] for _, v in items]))
        if method == "shape"
        else 0
    )


def circle(x):
    dx, dy = x[3:5] / 20
    return float(np.clip(-2 * dx / (dx * dx + dy * dy + 1e-8), -7, 7))


class AffordanceNet(nn.Sequential):
    def __init__(self):
        super().__init__(
            nn.Linear(5, 24), nn.SiLU(), nn.Linear(24, 16), nn.SiLU(), nn.Linear(16, 1)
        )

    @torch.no_grad()
    def choose(self, items, intent):
        return int(self(torch.tensor(features(items, intent))).argmax())


class ConstraintNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.shared = nn.Sequential(
            nn.Linear(6, 32), nn.SiLU(), nn.Linear(32, 32), nn.SiLU()
        )
        self.cls = nn.Linear(32, 3)
        self.reg = nn.Linear(32, 1)

    def forward(self, x):
        h = self.shared(x)
        return self.cls(h), self.reg(h).squeeze(-1)

    @torch.no_grad()
    def predict(self, x):
        logits, k = self(torch.tensor(x))
        prob = logits.softmax(-1)
        i = int(prob.argmax())
        return [0, 1, -1][i] * min(7, max(2, float(k) * 5)), float(prob.max())


def path(start, k, a, b, n):
    s = np.linspace(a, b, n)
    x, y = (
        (np.zeros_like(s), -s)
        if abs(k) < 1e-5
        else ((np.cos(s * k) - 1) / k, -np.sin(s * k) / k)
    )
    return start + np.column_stack([x, y, np.zeros_like(x)])
