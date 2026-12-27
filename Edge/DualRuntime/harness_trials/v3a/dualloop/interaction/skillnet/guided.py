"""Frozen-LLM curriculum experiment. No model-generated code is executed."""

import json, sys, csv, hashlib, time, os, re
from pathlib import Path
from collections import Counter
from .evaluate import load, Chunk, torch
from .matched import matched
from .episodes import Scene, setup, Interaction3D, np

CASES = ["plain", "size", "tilt", "stress", "tiny"]
MODES = ["A1", "A2", "A3", "A4", "A5"]
SPLIT = {"dev": (410001, 90), "sealed": (537000, 300)}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def lock(src):
    return dict(
        splits=SPLIT,
        cases=CASES,
        weights={
            p: digest(src / p)
            for p in ["chunk.pt", "memory.pt", "updated.pt", "demo.jsonl"]
        },
        rounds=3,
        updates=300,
        fresh=1400,
        seed=912,
        gate="beat A1 and A2 by paired exact test; no per-stratum regression vs A0; no automatic publish",
    )


def write(p, d):
    with p.open("x", encoding="utf8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def bench(src, out, models, split, tag):
    torch.set_num_threads(1)
    orig, mem = load(src)
    nets = {}
    for m, path in models.items():
        if path is None:
            nets[m] = orig
        else:
            obj = Chunk()
            obj.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
            nets[m] = obj.eval()
    s = Scene()
    eye = Interaction3D(fast_rgb=True)
    start, n = SPLIT[split]
    results = {m: {case: Counter() for case in CASES} for m in models}
    try:
        setup(s, 111, "plain")
        eye.simulate_pull(s)
        with (out / (tag + ".csv")).open("x", newline="") as f:
            w = csv.writer(f)
            w.writerow(["seed", "case", "mode", "status", "ms", "net_us"])
            for i in range(n):
                case = CASES[(i // 3) % 5]
                order = list(models)
                j = i % len(order)
                order = order[j:] + order[:j]
                if (i // len(order)) % 2:
                    order.reverse()
                for name in order:
                    setup(s, start + i, case)
                    rec = dict(network_us=0)
                    t = time.perf_counter()
                    reason = matched(
                        s,
                        eye,
                        "A0" if name == "geo" else "B4",
                        (orig, mem, nets[name]),
                        rec,
                    )
                    w.writerow(
                        [
                            start + i,
                            case,
                            name,
                            reason,
                            (time.perf_counter() - t) * 1000,
                            rec["network_us"],
                        ]
                    )
                    results[name][case][reason] += 1
                f.flush()
    finally:
        s.r.close()
    write(out / (tag + ".json"), results)
    return results


def main():
    src, out = map(Path, sys.argv[1:3])
    op = sys.argv[3]
    if op == "init":
        out.mkdir(exist_ok=False)
        write(out / "lock.json", lock(src))
        print(bench(src, out, {"A0": None}, "dev", "dev0"))
        return
    assert read(out / "lock.json") == json.loads(json.dumps(lock(src)))
    if op == "test":
        paths = {m: out / (m + "-3.pt") for m in MODES}
        write(out / "frozen.json", {m: digest(p) for m, p in paths.items()})
        bench(
            src,
            out,
            dict(A0=None, **paths, historical=src / "updated.pt", geo=None),
            "sealed",
            "held",
        )
    else:
        from .curriculum import train

        train(src, out, int(op), bench)


if __name__ == "__main__":
    main()
