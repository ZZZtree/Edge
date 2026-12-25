from data import *
import sys, time

sys.path.insert(0, str(d / "mini"))
import torch, torch.nn.functional as F
from transformers import Qwen3_5ForCausalLM, Qwen3_5TextConfig
from tokenizers import Tokenizer
from safetensors import safe_open

torch.manual_seed(81)
torch.set_num_threads(3)
base = d / "Qwen2B"
tok = Tokenizer.from_file(str(base / "tokenizer.json"))
ids = [tok.encode(y, add_special_tokens=False).ids for y in labels]
assert all(len(i) == 1 for i in ids)
print(ids)
cfg = Qwen3_5TextConfig(**json.loads((base / "config.json").read_text())["text_config"])
with torch.device("meta"):
    model = Qwen3_5ForCausalLM(cfg)
with safe_open(base / "model.safetensors", framework="pt") as sf:
    state = {
        k.removeprefix("model.language_model."): sf.get_tensor(k)
        for k in sf.keys()
        if k.startswith("model.language_model.")
    }
    model.model.load_state_dict(state, strict=True, assign=True)
    model.tie_weights()
model.model.rotary_emb = type(model.model.rotary_emb)(config=cfg)
model.requires_grad_(False).eval().cuda()
head = model.lm_head.weight[[i[0] for i in ids]].float()
cache = {}


def capture(name):
    def hook(_, args):
        cache[name] = args[0][:, -1].detach().float()

    return hook


down = model.model.layers[-1].mlp.down_proj
norm = model.model.norm
handles = [
    down.register_forward_pre_hook(capture("x")),
    norm.register_forward_pre_hook(capture("r")),
]


def prompt(x, sysmsg):
    return tok.encode(
        "<|im_start|>system\n"
        + sysmsg
        + "<|im_end|>\n<|im_start|>user\n"
        + x["text"]
        + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n",
        add_special_tokens=False,
    ).ids


@torch.no_grad()
def feats(rows, msg):
    ts = [prompt(x, msg) for x in rows]
    out = []
    for j in range(0, len(ts), 8):
        batch = ts[j : j + 8]
        n = max(map(len, batch))
        x = torch.tensor(
            [[cfg.pad_token_id or 248044] * (n - len(t)) + t for t in batch],
            device="cuda",
        )
        mask = torch.tensor(
            [[0] * (n - len(t)) + [1] * len(t) for t in batch], device="cuda"
        )
        h = (
            model.model(input_ids=x, attention_mask=mask, use_cache=False)
            .last_hidden_state[:, -1]
            .float()
        )
        out.append((cache["x"], cache["r"], h @ head.T))
        if j % 64 == 0:
            print("features", j, len(ts), torch.cuda.max_memory_allocated() / 1e9)
    return tuple(torch.cat(q) for q in zip(*out))
