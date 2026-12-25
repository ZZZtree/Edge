"""Build a standalone HTML report for the 3x3 run. No network calls."""

from pathlib import Path
import numpy as np, json, sys

root = Path(sys.argv[1])
trials = json.loads((root / "summary.json").read_text(encoding="utf-8"))
plans = json.loads((root / "plans.json").read_text(encoding="utf-8"))
assert len(trials) == 9
for line in (root / "events.txt").read_text().splitlines():
    a = line.split()
    if not a:
        continue
    if a[0] == "TRIAL":
        trial = trials[a[1]]
        trial["frames"] = []
        trial["prefills"] = []
    elif len(a) == 7 and a[1] == "V":
        trial["frames"].append([int(a[2]), round(float(a[3]) - float(a[2]), 3)])
    elif len(a) == 7 and a[1] == "Q":
        trial["prefills"].append([int(a[2]), round(float(a[5]), 2)])
for tag, t in trials.items():
    t["gaps"] = np.loadtxt(root / (tag + "-gaps.csv"), delimiter=",", skiprows=1)[
        :, 1
    ].tolist()
    assert len(t["frames"]) == t["V"]["n"]
    assert len(t["gaps"]) == t["ctrl_steps"]
    assert len(t["prefills"]) == 2
    assert t["chunk_counts"] == {"b": [0, 0], "u": [16, 16], "r": [16, 3]}[t["mode"]]
    assert t["action"] == plans[t["scene"]][2]
    assert abs(t["contact_mu_min"] - t["friction"]) < 0.001
metrics = {}
for k in "bur":
    group = [t for t in trials.values() if t["mode"] == k]
    v = [f[1] for t in group for f in t["frames"]]
    ctrl = [x for t in group for x in t["gaps"]]
    data = dict(
        n=len(v),
        passed=sum(t["success"] for t in group),
        p99=round(float(np.percentile(v, 99)), 2),
        late=sum(x > 33 for x in v),
        skipped=sum(t["V"]["skipped"] for t in group),
        control=round(float(np.percentile(ctrl, 99)), 2),
        long_ctrl=sum(x > 20 for x in ctrl),
        worst_ctrl=round(max(ctrl), 2),
        ttft=round(float(np.mean([x for t in group for x in t["Q"]["ttft_ms"]])), 1),
        first=round(float(np.mean([t["Q"]["ttft_ms"][0] for t in group])), 1),
        second=round(float(np.mean([t["Q"]["ttft_ms"][1] for t in group])), 1),
        cpu=round(float(np.mean([t["cpu_avg_pct"] for t in group])), 1),
        gpu=round(float(np.mean([t["gpu_avg_pct"] for t in group])), 1),
        mb=max(t["ram_peak_mb"] for t in group),
    )
    metrics[k] = data
    print(k, data)
(root / "pooled.json").write_text(json.dumps(metrics, indent=2))
for t in trials.values():
    del t["gaps"]
template = (Path(__file__).parent / "report.html").read_text(encoding="utf-8")
output = template.replace(
    "/*DATA*/",
    json.dumps([plans, trials, metrics], ensure_ascii=False).replace("<", "\\u003c"),
)
(root / "Marvin21.html").write_text(output, encoding="utf-8")
