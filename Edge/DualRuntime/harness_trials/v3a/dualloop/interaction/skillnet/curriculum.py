"""Budgeted data curricula. Same physical replay, optimizer and random streams."""

import itertools, math, json, time, re
import numpy as np
import torch
from .chunk import Chunk, Recall, condition, tensor
from .episodes import D, arc
from .guided import read, write, MODES

GRID = [
    [5, 8, 11, 13, 16],
    [15, 30, 45, 55, 70],
    [0.3, 0.8, 1.4, 2, 3],
    [0, 0.2, 0.4, 0.6, 0.8],
]


def decode(code):
    if not re.fullmatch("[A-E][1-5]{4}", code):
        raise ValueError("teacher response outside grammar")
    return [g[int(x) - 1] for g, x in zip(GRID, code[1:])]


def numeric(stats, prior=None):
    # Enumerate the bounded 625-point grid on a coverage surrogate, not the test.
    envelopes = {
        "plain": (7.15, 24, 0.5),
        "size": (9.1, 24, 0.5),
        "tiny": (11.77, 24, 0.5),
        "tilt": (7.15, 49, 0.5),
        "stress": (7.15, 24, 2),
    }
    w = np.array([19 - stats[k].get("ok", 0) for k in envelopes], float)
    w /= w.sum()
    targets = np.array(list(envelopes.values()))

    def loss(opt):
        ratio = np.array(opt[:3]) / targets
        penalty = (
            np.maximum(0, 1 - ratio) ** 2 * 6 + np.maximum(0, ratio - 1) ** 2 * 0.15
        ).sum(1)
        cost = float(w @ penalty) + (opt[3] - 0.8 * w[2]) ** 2
        if prior is not None:
            cost += 0.65 * np.sum(((np.array(opt) - prior) / [11, 55, 2.7, 0.8]) ** 2)
        return float(cost)

    return list(min(itertools.product(*GRID), key=loss))


def strategy(m, i, out):
    if m == "A1":
        return ["random per sample"]
    if m == "A5":
        return [13, math.degrees(0.95), 1.4, 0.0]
    if m in ("A3", "A4"):
        prior = decode(read(out / f"advice{i}.json")[m]["raw"])
        if m == "A3":
            return prior
    else:
        prior = None
    return numeric(read(out / f"dev{i-1}.json")[m if i > 1 else "A0"], prior)


def augment(opt, i):
    rng = np.random.default_rng(1000 + i)
    random = np.random.default_rng(55 + i)
    for j in range(1400):
        span, tiltmax, noise, bias = (
            [random.choice(x) for x in GRID] if len(opt) == 1 else opt
        )
        tilt = np.deg2rad(rng.uniform(-tiltmax, tiltmax))
        sign = rng.choice([-1, 1])
        k = sign * span * rng.uniform(0.7 if rng.random() < bias else 0, 1)
        if j % 6 == 0:
            k = 0.0
        d = arc(k, [0, -np.cos(tilt), np.sin(tilt)])
        a = (np.arange(1, 5) + rng.uniform(-0.23, 0.1, 4)) * D
        x = -a * np.sinc(k * a / np.pi / 2) * np.sin(k * a / 2)
        y = a * np.sinc(k * a / np.pi)
        pts = np.stack([x, -y * np.cos(tilt), y * np.sin(tilt)], axis=-1)
        yield np.vstack([np.zeros(3), pts]) + rng.normal(
            0, rng.uniform(0.0001, noise / 1000), (5, 3)
        ), d


def pack(pairs, mem):
    examples = []
    for pts, d in pairs:
        prior = mem.rank(pts[:3])[0]
        for k in (prior, None):
            examples.append((*condition(pts, k), d[4:]))
    return [tensor(a) for a in zip(*examples)]


def train(src, out, i, bench):
    if i not in (1, 2, 3):
        raise ValueError()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    mem = Recall(src / "memory.pt")
    rows = [json.loads(x) for x in (src / "demo.jsonl").read_text().splitlines()][:1800]
    replay = pack(
        (
            (np.array(r["obs"][:5]), np.diff(r["cmd"], axis=0) / D)
            for r in rows
            if r["status"] == "ok"
        ),
        mem,
    )
    configs = {m: strategy(m, i, out) for m in MODES}
    write(out / f"configs{i}.json", configs)
    paths = {}
    for m, opt in configs.items():
        t = time.monotonic()
        paths[m] = out / f"{m}-{i}.pt"
        if paths[m].exists():
            raise FileExistsError(paths[m])
        torch.manual_seed(912 + i)
        actor = Chunk()
        actor.load_state_dict(
            torch.load(
                src / "chunk.pt" if i == 1 else out / f"{m}-{i-1}.pt",
                weights_only=True,
                map_location="cpu",
            )
        )
        actor.to(dev)
        optim = torch.optim.AdamW(actor.parameters(), lr=0.0006 / i)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(optim, 300)
        h, c, y = [
            torch.cat(x).to(dev) for x in zip(replay, pack(augment(opt, i), mem))
        ]
        for step in range(300):
            ix = torch.randint(len(h), (128,), device=dev)
            loss = (actor(h[ix], c[ix])[0][:, :4] - y[ix]).abs().mean()
            optim.zero_grad()
            loss.backward()
            optim.step()
            sched.step()
        if not torch.isfinite(loss):
            raise ValueError("nonfinite loss")
        torch.save(actor.state_dict(), paths[m])
        print(m, dev, opt, loss.item(), time.monotonic() - t, flush=True)
    bench(src, out, paths, "dev", f"dev{i}")
