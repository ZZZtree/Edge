"""Matched four-probe controls. No simulator labels in candidate selection."""

import time
from .episodes import *
from .memory import torch


def matched(s, model, method, nets, stats):
    if method == "A0":
        return model.simulate_pull(s)["status"]
    out = probe(s, model)
    if isinstance(out, str):
        return out
    pts, cmd = out
    net, mem, updated = nets
    for i in range(2):
        d = unit(geometric(pts) + (pts[-1] + [0, 0.007, 0] - cmd[-1]) * 0.5 / D)
        end = cmd[-1] + D * d
        if s.drive(np.linspace(cmd[-1], end, 73)) > 0.033:
            return "tracking"
        cmd.append(end)
        if not observe(s, end, pts):
            return "vision_lost"
    x, y, z = pts[-1] - pts[0]
    a = 2 * np.arctan2(-x, np.hypot(y, z))
    k = analytic(pts)
    if abs(k) < 0.8:
        k = a = 0.0

    def extrap(curvature):
        theta = a + curvature * D * (np.arange(4) + 0.5)
        return np.outer(np.cos(theta), plane(pts)) - np.outer(
            np.sin(theta), [1.0, 0, 0]
        )

    baseline = extrap(k)
    prior = None
    if method in ["B1", "B3", "B4", "guard"]:
        t = time.perf_counter_ns()
        prior = mem.rank(pts)[0]
        stats["retrieval_us"] = (time.perf_counter_ns() - t) / 1000
    if method == "B1":
        directions = extrap(prior)
    elif method == "G":
        directions = baseline
    else:
        t = time.perf_counter_ns()
        from .chunk import condition, tensor, F

        h, c = condition(pts, prior)
        with torch.inference_mode():
            policy = updated if method in ["B4", "guard", "B4no"] else net
            pred = policy(tensor(h)[None], tensor(c)[None])[0][0, :4]
            if not torch.isfinite(pred).all() or pred.norm(dim=-1).min() < 0.25:
                return "rejected"
            directions = F.normalize(pred, dim=-1).numpy()
        stats["chunks"] = 1
        stats["network_us"] = (time.perf_counter_ns() - t) / 1000
        if method == "guard":
            disagreement = (
                np.max(np.linalg.norm(np.cumsum(directions - baseline, axis=0), axis=1))
                * D
            )
            stats["fallback"] = int(disagreement > 0.012)
            if stats["fallback"]:
                directions = baseline
    for i, d in enumerate(directions):
        end = cmd[-1] + d * D
        if s.drive(np.linspace(cmd[-1], end, 73)) > 0.033:
            return "tracking"
        cmd.append(end)
        if i != 3:
            items = detect(s.rgb(), fast=True)
            if items and min(np.linalg.norm(c[0] - end) for c in items) > 0.06:
                return "ambiguous"
    return score(s, 0)
