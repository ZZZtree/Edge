from learn import *

for h in handles:
    h.remove()
import statistics

cases = [test[i] for i in [1, 7, 13, 19, 25]] + stress[::4]


def infer(txt, msg):
    x = torch.tensor([prompt(txt, msg)], device="cuda")
    return (
        (
            model.model(input_ids=x, attention_mask=torch.ones_like(x), use_cache=False)
            .last_hidden_state[:, -1]
            .float()
            @ head.T
        )
        .argmax()
        .item()
    )


times = {}
with torch.no_grad():
    for tag in ["strict", "sft", "rsi", "strict"]:
        if tag != "strict":
            w = torch.load(d / (tag + ".pt"), weights_only=True)
            a, b = w["A"].cuda(), w["B"].cuda()
            hook = down.register_forward_hook(
                lambda m, i, z: (
                    z.float() + 2 * F.linear(F.linear(i[0].float(), a), b)
                ).to(z.dtype)
            )
        pred = [labels[infer(r, strict)] for r in data]
        ref = list(
            map(
                json.loads,
                (d / (tag + ".jsonl")).read_text(encoding="utf8").splitlines(),
            )
        )
        print("replay", tag, sum(p == x["pred"] for p, x in zip(pred, ref)), len(pred))
        for x, p in zip(ref, pred):
            x["pred"] = p
        save(tag + "_live", ref)
        lat = []
        for row in cases * 3:
            t = time.perf_counter()
            infer(row, strict)
            lat.append((time.perf_counter() - t) * 1000)
        print("latency", tag, statistics.median(lat), sorted(lat)[28])
        times.setdefault(tag, []).extend(lat)
        if tag != "strict":
            hook.remove()
(d / "latency.json").write_text(json.dumps(times))
