from learn import *

# This adapter sees the 46 historic inputs; only the 20 stress commands are evaluation.
torch.manual_seed(81)
with torch.no_grad():
    A.normal_(0, 0.01)
    B.zero_()
Y[:46] = torch.tensor([labels.index(r["teacher"]) for r in data[:46]], device="cuda")
fit(torch.arange(46, device="cuda"), 15, 0.002)
out = [
    dict(**r, pred=labels[p])
    for r, p in zip(stress, scores(slice(46, 66)).argmax(1).tolist())
]
print("teacher only", sum(x["label"] == x["pred"] for x in out))
save("distill_stress", out)
torch.save(
    {"A": A.detach().cpu(), "B": B.detach().cpu(), "scale": 2, "labels": labels},
    d / "distill.pt",
)
