"""Offline teacher adaptation, using successful old prefixes and independent new math demos."""

from .chunk import *
from .episodes import arc


def refine(root):
    torch.manual_seed(787)
    rng = np.random.default_rng(413)
    rows = [json.loads(x) for x in (root / "demo.jsonl").read_text().splitlines()][
        :1800
    ]
    memory = Recall(root / "memory.pt")
    examples = []

    def add(pts, d):
        k = memory.rank(pts[:3])[0]
        for prior in (k, None):
            examples.append((*condition(pts, prior), d[4:]))

    for r in rows:
        if r["status"] == "ok":
            add(np.array(r["obs"][:5]), np.diff(r["cmd"], axis=0) / D)
    old = len(examples)
    for i in range(4200):
        tilt = rng.uniform(-0.95, 0.95)
        k = rng.uniform(-13, 13) if i % 6 else 0.0
        d = arc(k, [0, -np.cos(tilt), np.sin(tilt)])
        # Variable probe progress, no exact simulator or test poses.
        a = (np.arange(1, 5) + rng.uniform(-0.23, 0.1, 4)) * D
        x = -a * np.sinc(k * a / np.pi / 2) * np.sin(k * a / 2)
        y = a * np.sinc(k * a / np.pi)
        pts = np.stack([x, -y * np.cos(tilt), y * np.sin(tilt)], axis=-1)
        pts = np.vstack([np.zeros(3), pts]) + rng.normal(
            0, rng.uniform(0.0001, 0.0014), (5, 3)
        )
        add(pts, d)
    model = Chunk()
    model.load_state_dict(
        torch.load(root / "chunk.pt", map_location="cpu", weights_only=True)
    )
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=0.0006)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, 900)
    h, c, y = [tensor(x).to(device) for x in zip(*examples)]
    for i in range(900):
        ix = torch.randint(len(h), (128,), device=device)
        loss = (model(h[ix], c[ix])[0][:, :4] - y[ix]).abs().mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
        scheduler.step()
    torch.save(model.state_dict(), root / "updated.pt")
    print("old physical", old // 2, "synthetic", 4200, "loss", loss.item())


if __name__ == "__main__":
    refine(Path(sys.argv[1]))
