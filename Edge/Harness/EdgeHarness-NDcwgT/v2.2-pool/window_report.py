"""Recalculate window scheduling results. Python 3 + NumPy, no GPU required."""

from pathlib import Path
import csv, sys, json
import numpy as np


def read(root, name):
    with (root / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def write(root, name, rows):
    with (root / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def values(rows, key):
    return np.array([float(r[key]) for r in rows])


def lat(rows):
    return values(rows, "end") - values(rows, "due")


def mean(a):
    return round(float(np.mean(a)), 3)


def pct(a, q=99):
    return round(float(np.percentile(a, q)), 3)


def check(q, v, b):
    s = int(q["scene"])
    assert [int(r["index"]) for r in v] == list(range(60))
    assert [int(r["due"]) for r in v] == [
        40 * i if not s or i >= 40 else i * 25 if i < 16 else 1000 + 25 * (i - 16)
        for i in range(60)
    ]
    assert np.all(values(v, "start") >= values(v, "due") - 0.001)
    assert np.all(values(v, "end") >= values(v, "start"))
    assert np.all(np.isfinite(values(v, "score")))
    assert int(q["saved"]) == 416 and len(q["tokens"].split(":")) == 12
    assert q["choice"] == ("A" if float(q["margin"]) >= 0 else "B")
    assert (
        79.99
        <= float(q["pstart"])
        <= float(q["pend"])
        <= float(q["first"])
        <= float(q["finish"])
    )
    assert float(q["ask"]) == 1600
    pos = 0
    last = -1
    for row in b:
        n = int(row["n"])
        assert n > 0 and int(row["pos"]) == pos and int(row["phase"]) == int(pos < 416)
        start = float(row["start"])
        assert start >= last - 0.001 and (pos < 416 or start >= 1599.99)
        last = start + float(row["wall"])
        if pos < 416:
            assert pos + n <= 416 and last <= float(q["pend"]) + 0.01
        pos += n
    assert pos == 512 and last <= float(q["first"]) + 0.01


def stats(group):
    q = [x[0] for x in group]
    v = [r for _, vs, _ in group for r in vs]
    pre = [r for r in v if int(r["due"]) < 1600]
    post = [r for r in v if int(r["due"]) >= 1600]
    blocks = [r for _, _, bs in group for r in bs if r["phase"] == "1"]
    elapsed = values(q, "first") - 1600
    costs = [
        sum(float(r["wall"]) for r in bs if r["phase"] == "1") for _, _, bs in group
    ]
    waits = [
        sum(float(r["planned_wait"]) for r in bs if r["phase"] == "1")
        for _, _, bs in group
    ]
    return dict(
        scene=q[0]["scene"],
        mode=q[0]["mode"],
        runs=len(q),
        frames=len(v),
        correct=sum(r["choice"] == "A" for r in q),
        v99=pct(lat(v)),
        vmax=pct(lat(v), 100),
        late40=int(sum(lat(v) > 40)),
        pre99=pct(lat(pre)),
        pre_mean=mean(lat(pre)),
        post99=pct(lat(post)),
        late25_pre=int(sum(lat(pre) > 25)),
        prefix_end=mean(values(q, "pend")),
        prefix_step=mean(costs),
        deferred=mean(waits),
        headroom=pct(1600 - values(q, "pend"), 0),
        ttft=mean(elapsed),
        ttft_max=pct(elapsed, 100),
        finish=mean(values(q, "finish") - 1600),
        blocks=len(blocks) / len(q),
        sizes="/".join(map(str, sorted({int(r["n"]) for r in blocks}))),
        long_chunks=sum(int(r["n"]) >= 192 for r in blocks),
    )


def summarize(root, full=None):
    q, v, b = [read(root, k) for k in ("requests", "vision", "chunks")]
    assert q and len(v) == 60 * len(q)
    assert len(set(x["trial"] for x in q)) == len(q)
    assert len({r["label"] for r in v}) == 1
    assert np.ptp(values(v, "score")) < 0.0001
    trials = []
    traces = []
    by = {}
    seen = set()
    for t in q:
        vs, bs = ([r for r in rows if r["trial"] == t["trial"]] for rows in (v, b))
        check(t, vs, bs)
        key = (t["scene"], t["mode"])
        assert (*key, t["rep"]) not in seen
        seen.add((*key, t["rep"]))
        item = (t, vs, bs)
        by.setdefault(key, []).append(item)
        trials.append(dict(trial=t["trial"], rep=t["rep"], **stats([item])))
        traces.append(
            dict(
                q=t,
                vision=[[int(z["due"]), round(float(z["end"]), 3)] for z in vs],
                chunks=bs,
            )
        )
    assert sum(len(z["chunks"]) for z in traces) == len(b)
    summary = [stats(by[k]) for k in sorted(by)]
    for r in summary:
        print(
            *(
                r[k]
                for k in "scene mode runs v99 late40 pre99 pre_mean prefix_step headroom ttft finish sizes".split()
            )
        )
    write(root, "trials", trials)
    write(root, "summary", summary)
    data = dict(
        rows=summary,
        traces=traces,
        unique=len({t["tokens"] for t in q}),
        label=v[0]["label"],
    )
    if full is not None:
        import multi_report

        multi_report.main(full)
        compare = json.loads((full / "summary.json").read_text(encoding="utf8"))
        assert [r["mode"] for r in compare["metrics"]] == list("KLTW")
        assert len(set(r["n"] for r in compare["metrics"])) == 1
        data["full"] = compare
        data["integrated"] = read(full, "trials")
    template = Path(__file__).with_name("window_report.html")
    if template.exists():
        (root / "Window.html").write_text(
            template.read_text(encoding="utf8").replace(
                "/*DATA*/", json.dumps(data, allow_nan=False)
            ),
            encoding="utf8",
        )
    return data


if __name__ == "__main__":
    summarize(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
