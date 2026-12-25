from backbone import *

sets = [test, more, stress]
data = test + more + stress


def report(tag, pred):
    pred = pred.argmax(-1).tolist()
    output = []
    scores = []
    for group in sets:
        chunk = pred[: len(group)]
        pred = pred[len(group) :]
        scores.append(
            (
                sum(labels[k] == r["label"] for k, r in zip(chunk, group)),
                sum(
                    r["label"] in "停观拒" and labels[k] in "提搬"
                    for k, r in zip(chunk, group)
                ),
            )
        )
        output.extend([dict(**r, pred=labels[k]) for r, k in zip(group, chunk)])
    save(tag, output)
    print(tag, scores)


report("plain", feats(data, system)[2])
allrows = data + train + correction
X, R, raw = feats(allrows, strict)
Y = torch.tensor([labels.index(r["label"]) for r in allrows], device="cuda")
report("strict", raw)
A = torch.nn.Parameter(torch.randn(16, X.shape[1], device="cuda") * 0.01)
B = torch.nn.Parameter(torch.zeros(R.shape[1], 16, device="cuda"))


def scores(idx):
    h = R[idx] + F.linear(F.linear(X[idx], A), B) * 2
    return norm(h).float() @ head.T


def fit(idx, epochs, lr):
    opt = torch.optim.AdamW([A, B], lr=lr)
    for _ in range(epochs):
        for ix in idx[torch.randperm(len(idx))].split(16):
            opt.zero_grad()
            loss = F.cross_entropy(scores(ix), Y[ix])
            loss.backward()
            torch.nn.utils.clip_grad_norm_([A, B], 1)
            opt.step()
    print("loss", loss.item())


tr = torch.arange(len(data), len(data) + len(train), device="cuda")
fix = torch.arange(len(data) + len(train), len(allrows), device="cuda")
fit(tr, 5, 0.002)
for tag in ["sft", "rsi"]:
    if tag == "rsi":
        bad = fix[scores(fix).argmax(1) != Y[fix]]
        print("correction failures", bad.numel())
        if len(bad):
            fit(torch.cat([tr, bad.repeat(10)]), 2, 0.0008)
    report(tag, scores(slice(0, len(data))))
    torch.save(
        {"A": A.detach().cpu(), "B": B.detach().cpu(), "scale": 2, "labels": labels},
        d / (tag + ".pt"),
    )
print("done")
