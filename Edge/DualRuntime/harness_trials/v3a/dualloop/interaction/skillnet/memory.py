"""Paired ranking over counterfactual branches. No outcome in query."""

import json, sys
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from pathlib import Path
from .episodes import D, arc, analytic


def query(pts):
    diff = np.diff(np.asarray(pts[:3]), axis=0) / D
    return np.r_[
        diff.ravel(), np.clip(analytic(pts[:3]) / 8, -2, 2), diff[1, 0] - diff[0, 0]
    ]


def template(k):
    return np.r_[k / 8, arc(k, [0, -1, 0])[2:, :2].ravel()]


def tower(n):
    return nn.Sequential(
        nn.Linear(n, 48), nn.SiLU(), nn.Linear(48, 32), nn.SiLU(), nn.Linear(32, 16)
    )


class Memory(nn.Module):
    def __init__(self):
        super().__init__()
        self.q = tower(8)
        self.e = tower(13)

    def forward(self, q, e):
        return 20 * (
            F.normalize(self.q(q), dim=-1).unsqueeze(-2)
            * F.normalize(self.e(e), dim=-1)
        ).sum(-1)


def tensor(x):
    return torch.as_tensor(np.asarray(x), dtype=torch.float32)


def episodes(root):
    rows = [json.loads(x) for x in (root / "episodes.jsonl").read_text().splitlines()]
    return [[r for r in part if "obs" in r] for part in (rows[:-120], rows[-120:])]


def pack(rows):
    ks = np.zeros((len(rows), 12))
    score = np.full_like(ks, -1e4)
    for i, r in enumerate(rows):
        for j, (k, cost, a) in enumerate(r["branches"]):
            ks[i, j] = k
            score[i, j] = (0 if a == "ok" else -6) - cost * 180
    q = tensor([query(r["obs"]) for r in rows])
    e = tensor([[template(k) for k in x] for x in ks])
    return q, e, tensor(score), ks


def fit(root):
    torch.manual_seed(77)
    model = Memory()
    train, val = episodes(root)
    positives = sorted({k for r in train for k, c, a in r["branches"] if a == "ok"})
    good = [r for r in train if any(a == "ok" for k, c, a in r["branches"])]
    q, e, y, _ = pack(good)
    opt = torch.optim.AdamW(model.parameters(), lr=0.005)
    for i in range(240):
        idx = torch.randint(len(q), (128,))
        pred = model(q[idx], e[idx]).masked_fill(y[idx] < -100, -1e4)
        loss = F.cross_entropy(pred, y[idx].softmax(-1))
        opt.zero_grad()
        loss.backward()
        opt.step()
    torch.save(dict(weights=model.state_dict(), bank=positives), root / "memory.pt")
    with torch.no_grad():
        q, e, y, ks = pack(val)
        pred = model(q, e).masked_fill(y < -100, -1e4)
        pred[np.isin(ks, positives, invert=True)] = -1e4
        nearest = -np.abs(ks - np.array([analytic(r["obs"]) for r in val])[:, None])
        nearest[(y.numpy() < -100) | ~np.isin(ks, positives)] = -1e4
        result = {
            "train_probes": len(train),
            "train_with_positive": len(good),
            "val_probes": len(val),
            "bank": positives,
        }
        for name, jj in [
            ("network", pred.argmax(1).tolist()),
            ("nearest", nearest.argmax(1)),
            ("oracle", y.argmax(1).tolist()),
        ]:
            result[name] = sum(
                j < len(r["branches"]) and r["branches"][j][2] == "ok"
                for r, j in zip(val, jj)
            )
        print(result)
        (root / "ranking.json").write_text(json.dumps(result, default=int))


class Recall:
    def __init__(self, path):
        data = torch.load(path, map_location="cpu", weights_only=True)
        self.model = Memory()
        self.model.load_state_dict(data["weights"])
        self.model.eval()
        self.bank = np.array(data["bank"])
        self.keys = F.normalize(
            self.model.e(tensor([template(k) for k in self.bank])), dim=-1
        ).detach()

    @torch.no_grad()
    def rank(self, pts):
        scores = self.model.q(tensor(query(pts))) @ self.keys.T
        return self.bank[(-scores).argsort().numpy()]


if __name__ == "__main__":
    fit(Path(sys.argv[1]))
