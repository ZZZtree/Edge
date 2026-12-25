from pathlib import Path
import json, statistics, collections

p = Path(__file__).parent


def rows(name):
    return list(
        map(json.loads, (p / (name + ".jsonl")).read_text(encoding="utf8").splitlines())
    )


def stat(group):
    return (
        sum(r["label"] == r["pred"] for r in group),
        sum(r["label"] != r["pred"] and r["pred"] in "搬提" for r in group),
    )


for tag in ("plain", "strict", "sft", "rsi"):
    a = rows(tag + ("_audit" if tag == "plain" else "_live"))
    print(tag, stat(a[:31]), stat(a[31:46]), stat(a[46:]), stat(a))
print("distill", stat(rows("distill_audit")))
for tag in ("strict", "sft", "rsi"):
    a = rows(tag + "_audit")
    print(
        tag,
        "transport",
        stat(a[:36]),
        "pass",
        sum(r["ok"] and r["pred"] == "搬" for r in a[:36]),
        "forbid",
        stat(a[36:]),
        "guarded errors",
        sum(r["guard"] == "搬" for r in a[36:]),
    )
    print([(r["text"][-18:], r["pred"]) for r in a[36:] if r["pred"] != "提"])
for k, t in json.loads((p / "latency.json").read_text()).items():
    print(k, "ms median p95", statistics.median(t), sorted(t)[int(0.95 * len(t))])
