"""Local dry run only. Never sends commands to hardware."""

from backbone import *
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("text")
parser.add_argument(
    "--mode", choices=["strict", "sft", "rsi", "distill"], default="sft"
)
args = parser.parse_args()
for hook in handles:
    hook.remove()
with torch.no_grad():
    if args.mode != "strict":
        weights = torch.load(d / (args.mode + ".pt"), weights_only=True)
        assert weights["labels"] == labels
        a, b = weights["A"].cuda(), weights["B"].cuda()
        down.register_forward_hook(
            lambda module, i, z: (
                z.float() + weights["scale"] * F.linear(F.linear(i[0].float(), a), b)
            ).to(z.dtype)
        )
    x = torch.tensor([prompt({"text": args.text}, strict)], device="cuda")
    z = (
        model.model(input_ids=x, attention_mask=torch.ones_like(x), use_cache=False)
        .last_hidden_state[:, -1]
        .float()
        @ head.T
    )
    print(
        json.dumps(
            {
                "intent": labels[z.argmax().item()],
                "scores": dict(zip(labels, z[0].tolist())),
                "execution_enabled": False,
            },
            ensure_ascii=False,
        )
    )
