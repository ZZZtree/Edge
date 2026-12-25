"""Offline analysis of marked CUDA ranges, uninstrumented repeats and optional Marvin runs."""

from pathlib import Path
import csv, json, sqlite3, sys
from collections import Counter, defaultdict
import numpy as np
from multi_report import read, write, mean, pct


def profile(root):
    parts = []
    for variant, name in (("baseline", "profile"), ("skip", "lean")):
        path = root / (name + ".sqlite")
        if not path.exists() and name == "profile":
            path = root / "trace.sqlite"
        assert path.exists()
        with sqlite3.connect(path) as conn:
            for start, end, tag in conn.execute(
                "SELECT start,end,text FROM NVTX_EVENTS WHERE text LIKE 'tokens_%' ORDER BY start"
            ):
                n = int(tag.split("_")[1])
                kernels = conn.execute(
                    """SELECT k.start,k.end,s.value,k.gridX FROM CUPTI_ACTIVITY_KIND_KERNEL k
                    JOIN StringIds s ON k.shortName=s.id WHERE k.start>=? AND k.end<=? ORDER BY k.start""",
                    (start, end),
                ).fetchall()
                assert kernels
                cost = Counter()
                last = start
                busy = 0
                for a, b, label, grid in kernels:
                    busy += max(0, b - max(a, last))
                    last = max(last, b)
                    cost[label] += b - a
                if n > 1:
                    assert sum(
                        k[2] == "mul_mat_vec_q" and k[3] == 248320 for k in kernels
                    ) == (variant == "baseline")
                row = dict(
                    variant=variant,
                    tokens=n,
                    wall_ms=(end - start) * 1e-6,
                    kernels=len(kernels),
                    active_ms=busy * 1e-6,
                    mmq_ms=cost["mul_mat_q"] * 1e-6,
                    mmvq_ms=cost["mul_mat_vec_q"] * 1e-6,
                    gdn_ms=cost["gated_delta_net_cuda"] * 1e-6,
                    concat_ms=cost["concat_non_cont"] * 1e-6,
                )
                parts.append(row)
    assert len(parts) == 6
    write(root, "kernels", parts)
    return parts


def sweep(root):
    results = []
    rows = read(root, "bench")
    by = defaultdict(list)
    for r in rows:
        by[int(r["n"]), int(r["skip"]), int(r["rep"])].append(r)
    assert len(by) == 48
    for n in [16, 32, 64, 96, 128, 512]:
        ids = []
        for skip in range(2):
            totals = []
            inner = []
            final = []
            for rep in range(4):
                steps = by[n, skip, rep]
                assert [int(r["pos"]) for r in steps] == list(range(0, 512, n))
                assert int(steps[-1]["id"]) >= 0 and all(
                    int(x["id"]) < 0 for x in steps[:-1]
                )
                ids.append(int(steps[-1]["id"]))
                vals = [float(x["wall_ms"]) for x in steps]
                totals.append(sum(vals))
                inner += vals[:-1]
                final.append(vals[-1])
            results.append(
                dict(
                    n=n,
                    skip=skip,
                    calls=len(steps),
                    total=mean(totals),
                    per_token=mean(np.array(totals) / 512),
                    step=mean(inner) if inner else None,
                    final=mean(final),
                    best=min(totals),
                    worst=max(totals),
                    token=ids[-1],
                )
            )
        assert len(set(ids)) == 1
    write(root, "cost", results)
    return results


def simulation(root):
    import multi_report as m

    m.main(root)
    data = json.loads((root / "summary.json").read_text())
    raw = read(root, "prefill_steps")
    decisions = read(root, "language")
    rows = read(root, "trials")
    assert len(raw) == sum(16 if t["mode"] == "J" else 22 for t in rows)
    result = []
    for r in data["metrics"]:
        mode = r["mode"]
        matched = [t for t in rows if t["mode"] == mode]
        costs = []
        prefix = []
        tail = []
        skips = []
        for t in matched:
            ident = t["trial"]
            steps = [s for s in raw if s["trial"] == ident]
            assert sum(int(s["n"]) for s in steps) == 704
            for i in range(-1, 3):
                part = [s for s in steps if int(s["query"]) == i]
                size = 96 if mode == "J" and i >= 0 else 32
                assert [int(s["n"]) for s in part] == [size] * (
                    (416 if i < 0 else 96) // size
                )
                assert [int(s["pos"]) for s in part] == list(
                    range(0, 416, 32) if i < 0 else range(416, 512, size)
                )
                assert all(
                    int(s["state_only"])
                    == int(mode != "E" and (i < 0 or int(s["pos"]) + size < 512))
                    for s in part
                )
                elapsed = sum(float(s["ms"]) for s in part)
                if i < 0:
                    prefix.append(elapsed)
                else:
                    tail.append(elapsed)
            skips.append(sum(int(s["state_only"]) for s in steps))
            costs.append(sum(float(s["ms"]) for s in steps))
        result.append(
            dict(
                **r,
                step_sum=mean(costs),
                ms_token=mean(np.array(costs) / 704),
                prefix_sum=mean(prefix),
                suffix_sum=mean(tail),
                omitted=mean(skips)
            )
        )
    assert [r["mode"] for r in result] == list("EIJ")
    assert len(set(r["n"] for r in result)) == 1
    for mode in ("I", "J"):
        pairs = Counter()
        for a in decisions:
            if a["trial"][-1] != "E":
                continue
            b = next(
                b
                for b in decisions
                if b["trial"] == a["trial"][:-1] + mode and b["index"] == a["index"]
            )
            pairs["choices"] += a["choice"] == b["choice"]
            pairs["sequences"] += a["tokens"] == b["tokens"]
            pairs["exact_margin"] += a["margin"] == b["margin"]
        print(mode, dict(pairs))
        for r in result:
            if r["mode"] == mode:
                r.update(
                    {k: pairs[k] for k in ("choices", "sequences", "exact_margin")}
                )
            elif r["mode"] == "E":
                r.update(
                    dict(
                        choices=3 * r["n"],
                        sequences=3 * r["n"],
                        exact_margin=3 * r["n"],
                    )
                )
    write(root, "combined", result)
    return result


if __name__ == "__main__":
    root = Path(sys.argv[1])
    data = [profile(root), sweep(root)]
    print(*(list(x.values()) for x in data[1]), sep="\n")
    if len(sys.argv) > 2:
        data.append(simulation(Path(sys.argv[2])))
        template = Path(__file__).with_name("prefill_report.html")
        if template.exists():
            (root / "Prefill.html").write_text(
                template.read_text(encoding="utf8").replace(
                    "/*DATA*/", json.dumps(data, allow_nan=False)
                ),
                encoding="utf8",
            )
