"""Rebuild the ablation report from immutable CSV and time-aligned EMC samples."""

from pathlib import Path
import csv, json, sys, re
from collections import Counter
import numpy as np

root = Path(sys.argv[1])


def read(name):
    with (root / (name + ".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def avg(x):
    return round(float(np.mean(x)), 3)


def p99(x):
    return round(float(np.percentile(x, 99)), 3)


def col(g, k):
    return [float(r[k]) for r in g]


def aligned(g, file):
    intervals = [(float(r["start"]), float(r["end"])) for r in g]
    samples = []
    for line in (root / (file + ".emc")).read_text().splitlines():
        m = re.search(r"EMC_FREQ (\d+)%@(\d+).*GR3D_FREQ (\d+)%", line)
        if m and any(a <= float(line.split()[0]) <= b for a, b in intervals):
            samples.append([int(x) for x in m.groups()])
    assert len(samples) > 10
    emc, mhz, gpu = zip(*samples)
    return dict(emc=avg(emc), mhz=avg(mhz), gpu=avg(gpu), samples=len(samples))


def timing(g, deadline):
    t = col(g, "latency_ms")
    return dict(
        p99=p99(t),
        worst=round(max(t), 2),
        mean=avg(t),
        late=sum(x > deadline for x in t),
        n=len(t),
        queue=p99(col(g, "wait_ms")),
    )


prefill = read("prefill")
visual = read("visual")
assert (
    len(prefill) == 32
    and len(visual) == 4800
    and len(set(r["label"] for r in visual)) == 1
)
assert len(set(r["trial"] for r in prefill)) == 32
lm = []
for pressure in "01":
    base = [
        r["tokens"].split(":")
        for r in prefill
        if r["block"] == "512" and r["pressure"] == pressure
    ]
    for block in ("512", "32", "64", "-1"):
        g = [r for r in prefill if r["block"] == block and r["pressure"] == pressure]
        assert sorted(col(g, "rep")) == [0, 1, 2, 3]
        same = []
        lat = []
        for r in g:
            ids = r["tokens"].split(":")
            assert len(ids) == 64
            same.append(
                next(
                    (
                        k
                        for k, (a, b) in enumerate(zip(ids, base[int(r["rep"])]))
                        if a != b
                    ),
                    64,
                )
            )
            assert 32 * int(r["small"]) + 64 * int(r["large"]) == (
                0 if block == "512" else 512
            )
            assert (float(r["copies_ms"]) > 4900) == (pressure == "1")
            z = [t for t in visual if t["trial"] == r["trial"]]
            assert col(z, "at") == list(range(0, 4950, 33))
            lat.append(col(z, "latency_ms"))
        group = [t for t in visual if t["trial"] in {r["trial"] for r in g}]
        lm.append(
            dict(
                block=block,
                pressure=int(pressure),
                runs=len(g),
                ttft=avg(col(g, "ttft")),
                done=avg(col(g, "done")),
                small=sum(col(g, "small")),
                large=sum(col(g, "large")),
                equal=same.count(64),
                common=min(same),
                trace=[round(float(x), 2) for x in np.median(lat, axis=0)],
                **timing(group, 33),
                **aligned(g, "prefill")
            )
        )


def job_summary(kind, modes, repeat, fg, bg, n, m, deadline, window):
    trials = read(kind)
    work = read(kind + "_jobs")
    assert len(trials) == len(modes) * repeat and len(work) == len(trials) * (n + m)
    rows = []
    for k in modes:
        g = [r for r in trials if r["mode"] == k]
        assert sorted(col(g, "rep")) == list(range(repeat))
        for r in g:
            assert int(r["leases"]) == (0 if k == "dedicated" else n + m)
            assert Counter(w["kind"] for w in work if w["trial"] == r["trial"]) == {
                fg: n,
                bg: m,
            }
        tasks = [t for t in work if t["trial"] in {r["trial"] for r in g}]
        front = [t for t in tasks if t["kind"] == fg]
        back = [t for t in tasks if t["kind"] == bg]
        row = dict(
            mode=k,
            runs=len(g),
            **timing(front, deadline),
            bg=timing(back, window),
            spill=sum(x > 100 for x in col(back, "latency_ms")),
            **aligned(g, "contention" if kind == "cpu" else "gpu")
        )
        if kind == "cpu":
            row.update(
                cpu_s=avg(col(g, "cpu_s")), switches=avg(col(g, "context_switches"))
            )
        else:
            row.update(
                peak=int(max(col(g, "peak_allocated"))),
                slots=max(col(g, "peak_gpu")),
                yields=sum(col(g, "yields")),
            )
        rows.append(row)
    return rows


cpu = job_summary(
    "cpu",
    ["dedicated", "pool4", "reserve4", "reserve8"],
    8,
    "fg",
    "bg",
    80,
    128,
    10,
    200,
)
gpu = job_summary(
    "gpu",
    ["wide", "slots", "bytes", "arena", "sync4", "yield4"],
    6,
    "vision",
    "copy",
    36,
    48,
    33,
    198,
)
alloc = read("allocation")
assert len(alloc) == 4320
mem = []
for n in (1, 4):
    for kind in ("heap", "pinned", "device"):
        for pooled in "01":
            g = [
                r
                for r in alloc
                if r["kind"] == kind
                and r["threads"] == str(n)
                and r["pooled"] == pooled
            ]
            assert len(g) == n * 6 * 24 and all(
                col(
                    [r for r in g if r["thread"] == str(i) and r["rep"] == str(j)],
                    "mib",
                )
                == [1, 4, 8] * 8
                for i in range(n)
                for j in range(6)
            )
            mem.append(
                dict(
                    threads=n,
                    kind=kind,
                    pooled=int(pooled),
                    operations=len(g),
                    setup=avg(col(g, "setup_ms")),
                    wall=avg(col(g, "wall_ms")),
                    alloc_us=p99(
                        1000 * (np.array(col(g, "acquire_ms")) + col(g, "free_ms"))
                    ),
                    total=p99(col(g, "total_ms")),
                    transfer=p99(col(g, "transfer_ms")),
                    batch=avg(np.array(col(g, "wall_ms")) + col(g, "setup_ms")),
                )
            )
actions = read("actions")
assert len(actions) == 36
by_case = []
for idx in range(12):
    g = [r for r in actions if int(r["case"]) == idx]
    assert (
        len(g) == 3
        and len(set(r["command"] for r in g)) == 1
        and len(set(r["expected"] for r in g)) == 1
    )
    by_case.append(
        dict(
            prompt=g[0]["command"],
            key=g[0]["expected"],
            choices={r["block"]: r["predicted"] for r in g},
        )
    )
flat = []
data = dict(lm=lm, cpu=cpu, gpu=gpu, mem=mem, actions=by_case)
for suite in ("lm", "cpu", "gpu", "mem"):
    for row in data[suite]:
        flat.append(
            dict(
                suite=suite,
                **{k: v for k, v in row.items() if k not in ("trace", "bg")},
                **{"bg_" + k: v for k, v in row.get("bg", {}).items()}
            )
        )
with (root / "overview.csv").open("w", encoding="utf-8-sig", newline="") as file:
    w = csv.DictWriter(
        file, fieldnames=list(dict.fromkeys(k for row in flat for k in row))
    )
    w.writeheader()
    w.writerows(flat)
(root / "metrics.json").write_text(json.dumps(data, indent=2))
for name, rows in data.items():
    print(name)
    for r in rows:
        print({k: v for k, v in r.items() if k not in ("trace", "samples")})
page = Path(__file__).with_name("ablate_report.html")
if page.exists():
    (root / "Ablation.html").write_text(
        page.read_text(encoding="utf8").replace("/*DATA*/", json.dumps(data)),
        encoding="utf8",
    )
