"""Experience ranges in degrees, degrees, mm, mm, mm. No physics labels in memory."""

from servo_repair import *
import math

folder = OUT / "range"
folder.mkdir(exist_ok=True)
bounds = np.array([[-85, 85], [14, 32], [76, 125], [135, 195], [-18, 18]], float)
margin = np.array([4, 1.5, 2, 1.8, 3])


def feature(o):
    y = np.deg2rad(o["yaw"] * 2)
    return np.array(
        [
            o["width"] / 14,
            o["length"] / 36,
            np.sin(y),
            np.cos(y),
            o["xyz"][0] / 0.09,
            o["xyz"][1] / 0.09,
        ]
    )


def family(o):
    return (o["width"] + 2 < 30, o["width"] < 20, o["width"] >= 50)


def history():
    data = []
    for phase in ["learn", "gate"]:
        extra = repairs(phase)
        for r in load(phase):
            o = r["options"]["0"].get("sensor")
            if not o or not o["flat"]:
                continue
            vals = list(r["options"].values()) + list(
                extra.get(r["seed"], {}).get("candidates", {}).values()
            )
            for z in vals:
                if not z.get("config"):
                    continue
                y, p, x, h = z["config"]
                data.append(
                    dict(
                        seed=r["seed"],
                        o=o,
                        v=[y, p, x * 1000, h * 1000, z.get("shift", 0) * 1000],
                        passed=z["accept"],
                    )
                )
    return data


def quant(v, w, q):
    idx = v.argsort()
    s = np.cumsum(w[idx])
    return float(v[idx[np.searchsorted(s, q * s[-1])]])


def estimate(o, mem):
    if not o or not o["flat"]:
        return None
    near = {}
    for r in mem:
        if family(o) != family(r["o"]):
            continue
        d = float(np.linalg.norm(feature(o) - feature(r["o"])))
        if d <= 2.15:
            near.setdefault(r["seed"], [d, []])[1].append(r)
    group = sorted(near.values(), key=lambda z: z[0])[:10]
    V = []
    W = []
    n = 0
    den = 0
    for d, rows in group:
        w = math.exp(-d * d)
        den += w
        ok = [r for r in rows if r["passed"]]
        if ok:
            n += 1
        for r in ok:
            V.append(r["v"])
            W.append(w / len(ok))
    if n < 2:
        return None
    v = np.array(V)
    w = np.array(W)
    conf = min(1.0, min(1, n / 5) * sum(W) / den)
    if conf < 0.12:
        return None
    w /= w.sum()
    mu = w @ v
    spread = margin * (2 - conf)
    lo = np.maximum(bounds[:, 0], [quant(c, w, 0.1) for c in v.T] - spread)
    hi = np.minimum(bounds[:, 1], [quant(c, w, 0.9) for c in v.T] + spread)
    if np.any(lo > hi):
        return None
    cov = ((v - mu) * w[:, None]).T @ (v - mu) + np.diag((margin * 0.32) ** 2)
    return dict(
        support=n,
        neighbours=len(group),
        confidence=conf,
        lo=lo.tolist(),
        hi=hi.tolist(),
        mu=mu.tolist(),
        cov=cov.tolist(),
    )


def physical(b, o, k, v):
    y, p, x, h, s = v
    # Coupled correction of wrist height and finger clearance under a pitch change.
    floor = -min((u @ pitch(p).T)[:, 2].min() for u in tips(b, b.pre))
    h = np.clip(h, floor + 2, floor + min(o["size_mm"][2] * 0.65, 19))
    s = np.clip(s, -0.22 * o["length"], 0.22 * o["length"])
    return np.array([y, p, x, h, s])


def candidates(b, o, mem, mode, seed):
    prior = estimate(o, mem) if mode == "range" else None
    rng = np.random.default_rng(seed + 7345)
    params = []
    for i in [0, 2, 1]:
        k = configure(b, o, i)
        if not b.flat:
            return None, [None]
        y, p, x, z = b.config
        params.append(np.array([y, p, 1000 * x, 1000 * z, 0]))
    if abs(o["yaw"]) > 45:
        params.pop(1)
    for tag in ("reach", "miss", "slip", "clearance"):
        k, _ = propose(b, o, tag)
        y, p, x, z = b.config
        params.append(np.array([y, p, 1000 * x, 1000 * z, b.shift * 1000]))
    configure(b, o, 0)
    broad = [physical(b, o, k, v) for v in params]
    if mode == "clip" and abs(o["yaw"]) <= 45 and (o["yaw"] < -8 or o["yaw"] > 19):
        broad[:2] = broad[1::-1]
    if prior is None:
        return None, broad[:5]
    mu = np.array(prior["mu"])
    lo = np.array(prior["lo"])
    hi = np.array(prior["hi"])

    def local(scale):
        v = (
            mu
            if scale == 1
            else rng.multivariate_normal(mu, np.array(prior["cov"]) * scale**2)
        )
        v = np.clip(
            v,
            np.maximum(bounds[:, 0], mu + (lo - mu) * scale),
            np.minimum(bounds[:, 1], mu + (hi - mu) * scale),
        )
        return physical(b, o, k, v)

    # First local estimate, then widen. Full original sequence remains available for audit.
    return prior, [local(1), local(1.5), local(2)] + broad[:5]
