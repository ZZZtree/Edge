"""Small ACT-style decoder. Six relative translation tokens, execute two."""

from .memory import *
from .episodes import plane
import time


def condition(pts, prior):
    t = len(pts) - 1
    history = np.zeros((6, 4))
    history[:t, :3] = np.diff(pts, axis=0) / D
    history[:t, 3] = 1
    geometry = np.r_[
        plane(pts),
        np.clip(analytic(pts) / 8, -2, 2),
        t / 6,
        0 if prior is None else prior / 8,
        float(prior is not None),
    ]
    return history, geometry


class Chunk(nn.Module):
    def __init__(self):
        super().__init__()
        self.hist = nn.Linear(4, 48)
        self.info = nn.Linear(7, 48)
        self.pos = nn.Parameter(torch.randn(1, 6, 48) * 0.1)
        self.q = nn.Parameter(torch.randn(1, 6, 48) * 0.1)
        self.posterior = nn.Sequential(nn.Linear(25, 48), nn.SiLU(), nn.Linear(48, 16))
        self.z = nn.Linear(8, 48)
        self.dec = nn.TransformerDecoder(
            nn.TransformerDecoderLayer(48, 4, 96, dropout=0, batch_first=True), 2
        )
        self.out = nn.Linear(48, 3)

    def forward(self, h, c, y=None):
        if y is None:
            z = c.new_zeros((len(h), 8))
            kl = 0
        else:
            u, v = self.posterior(torch.cat((c, y.flatten(1)), 1)).chunk(2, 1)
            z = u + torch.randn_like(u) * torch.exp(0.5 * v)
            kl = (u.square() + v.exp() - 1 - v).mean() * 0.5
        memory = torch.cat(
            [self.hist(h) + self.pos, self.info(c)[:, None], self.z(z)[:, None]], 1
        )
        return self.out(self.dec(self.q.expand(len(h), -1, -1), memory)), kl

    @torch.no_grad()
    def predict(self, pts, prior):
        h, c = condition(pts, prior)
        raw = self(tensor(h)[None], tensor(c)[None])[0][0, :2]
        if not torch.isfinite(raw).all() or raw.norm(dim=-1).min() < 0.25:
            raise ValueError("invalid path")
        return F.normalize(raw, dim=-1).numpy()


def data(rows, recall):
    inputs = []
    for r in rows:
        if r["status"] != "ok":
            continue
        pts = np.array(r["obs"])
        prior = recall.rank(pts[:3])[0]
        for t in [2, 4, 6]:
            y = np.zeros((6, 3))
            y[: 8 - t] = np.diff(r["cmd"][t:], axis=0) / D
            for k in [None, prior]:
                inputs.append((*condition(pts[: t + 1], k), y))
    return [tensor(x) for x in zip(*inputs)]


def train(root):
    torch.manual_seed(321)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    rows = [json.loads(x) for x in (root / "demo.jsonl").read_text().splitlines()]
    assert len(rows) == 2000
    recall = Recall(root / "memory.pt")
    h, c, y = [x.to(dev) for x in data(rows[:1800], recall)]
    vh, vc, vy = [x.to(dev) for x in data(rows[1800:], recall)]
    model = Chunk().to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=0.002)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, 1600)
    best = float("inf")
    for i in range(1600):
        ix = torch.randint(len(y), (128,), device=dev)
        goal = y[ix]
        out, kl = model(h[ix], c[ix], goal)
        valid = goal.norm(dim=-1) > 0.1
        loss = ((goal - out).abs().mean(-1) * valid).sum() / valid.sum() + 0.035 * kl
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1)
        opt.step()
        schedule.step()
        if (i + 1) % 100 == 0:
            with torch.no_grad():
                err = (
                    (model(vh, vc)[0][:, :2] - vy[:, :2]).norm(dim=-1).mean().item()
                    * D
                    * 1000
                )
                if err < best:
                    best = err
                    torch.save(model.state_dict(), root / "chunk.pt")
                print(i + 1, round(err, 4), flush=True)
    stats = dict(
        device=dev,
        parameters=sum(p.numel() for p in model.parameters()),
        train_ok=len(y) // 6,
        val_ok=len(vy) // 6,
        best_first_two_mm=best,
    )
    print(stats)
    (root / "fit.json").write_text(json.dumps(stats))


if __name__ == "__main__":
    train(Path(sys.argv[1]))
