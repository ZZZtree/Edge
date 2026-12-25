"""Rebuild multimodel results from the Orin trace. Requires only NumPy."""

import csv, json, sys, re
from pathlib import Path
import numpy as np


def read(root, name):
    with (root / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(root, name, rows):
    with (root / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def col(items, k):
    return np.array([float(r[k]) for r in items])


def span(items, k, j):
    return (col(items, k) - col(items, j)) * 1000


def mean(x):
    return round(float(np.mean(x)), 3)


def pct(x, q=99):
    return round(float(np.percentile(x, q)), 3)


def samples(root):
    data = []
    for line in (root / "device.log").read_text(encoding="utf8").splitlines():
        if not line.strip():
            continue

        def number(pattern, default=None):
            r = re.search(pattern, line)
            return float(r[1]) if r else default

        cpu = re.search(r"CPU \[(.*?)\]", line)
        if not cpu or "GR3D_FREQ" not in line:
            continue
        usages = [int(v.split("%")[0]) if "%" in v else 0 for v in cpu[1].split(",")]
        data.append(
            dict(
                t=float(line.split()[0]),
                cpu=mean(usages),
                gpu=number(r"GR3D_FREQ (\d+)%"),
                ram=number(r"RAM (\d+)/"),
                emc=number(r"EMC_FREQ (\d+)%"),
                temp=number(r"tj@([\d.]+)C"),
            )
        )
    return data


def verify(d, f, q, u, p, blocks=None):
    mode = d["mode"]
    assert d["trial"].endswith("-" + mode)
    assert d["feedback"] == 75
    assert d["begin"] < d["start"] < d["end"] <= d["finish"]
    assert np.allclose(
        col(q, "sent") - d["start"],
        np.array([1.6, 5.12, 8.4]) + np.array(d["late_ms"])[[320, 1024, 1680]] / 1000,
        atol=0.01,
    )
    assert np.allclose(col(q, "sent"), col(u, "sent"), rtol=0, atol=1e-5)
    assert [r["seq"] for r in f] == list(map(str, range(300)))
    assert [r["index"] for r in q] == [r["index"] for r in u] == ["0", "1", "2"]
    assert (
        d["leases"]
        == dict(
            A=0,
            B=306,
            C=306,
            D=306,
            E=307,
            I=307,
            U=307,
            P=307,
            S=307,
            J=307,
            K=307,
            L=307,
            T=307,
            W=307,
        )[mode]
    )
    assert len(d["late_ms"]) == 2400 and len(d["gaps"]) == 2399
    assert len(d["gate_wait_ms"]) == 3
    assert np.allclose(np.diff(d["late_ms"]) + 5, d["gaps"], atol=0.00003)
    due = 0.035 + 0.04 * np.arange(300)
    if mode in "KLTW":
        due[:16] = np.arange(16) * 0.025
        due[16:40] = 1.0 + np.arange(24) * 0.025
        assert blocks and p
        pos = 0
        last = 0
        for b in blocks:
            assert int(b["pos"]) == pos and int(b["n"]) > 0
            assert float(b["start"]) >= last - 0.001
            last = float(b["start"]) + float(b["wall"])
            pos += int(b["n"])
        assert pos == 416 and last <= (float(p[0]["end"]) - d["start"]) * 1000 + 0.02
        if mode in "KLT":
            assert list(col(blocks, "n")) == (
                [32] * 13 if mode == "K" else [128] * 3 + [32]
            )
        assert np.all(col(q, "small") == 3) and np.all(col(q, "large") == 0)
    assert np.allclose(col(f, "due") - d["start"], due, atol=0.00001)
    for rows, keys in (
        (f, "due captured ready start end"),
        (q, "sent start first end"),
        (u, "sent start end"),
    ):
        ks = keys.split()
        for a, b in zip(ks, ks[1:]):
            assert np.all(span(rows, b, a) >= -0.001)
        assert np.all(col(rows, "end") <= d["finish"] + 0.00001)
    assert np.all(col(f, "end")[:-64] < col(f, "captured")[64:]), "ring overwrite"
    assert np.all(np.isfinite(col(f, "score"))) and all(a["text"].strip() for a in u)
    assert all(len(r["tokens"].split(":")) == (1 if mode in "US" else 32) for r in q)
    assert len(p) == int(mode in "EIJUPSKLTW")
    if p:
        if mode in "EIJUPS":
            assert int(p[0]["small"]) == 13 and int(p[0]["large"]) == 0
        else:
            assert int(p[0]["small"]) == sum(int(b["n"]) == 32 for b in blocks)
            assert int(p[0]["large"]) == sum(int(b["n"]) == 64 for b in blocks)
        assert (
            d["start"]
            <= float(p[0]["start"])
            < float(p[0]["end"])
            <= float(q[0]["start"])
        )
    assert list(col(q, "saved")) == (
        [416] * 3
        if mode in "EIJUPSKLTW"
        else [0, 416, 416] if mode in "CD" else [0, 0, 0]
    )
    if mode == "J":
        assert np.all(col(q, "small") == 0) and np.all(col(q, "large") == 0)
    elif mode != "A":
        assert np.all(
            col(q, "small") * 32 + col(q, "large") * 64 + col(q, "saved") == 512
        )
    assert "".join(r["choice"] for r in q) == d["choices"]
    assert all(("A" if float(r["margin"]) >= 0 else "B") == r["choice"] for r in q)
    changes = int(d["choices"][1] == "B")
    moves = [r for r in d["trace"] if r["op"] == "move"]
    side = 28 if d["choices"][0] == "A" else -28
    assert d["invalidated"] == changes
    assert [m["version"] for m in moves] == [0, 0, 0, 0, changes]
    assert (
        [m["goal"] for m in moves]
        == [a[0] for a in d["used"]]
        == [side, 0, -side, 0, -16 if changes else 28]
    )
    assert d["success"] == (
        d["bilateral"]
        and d["released"]
        and max(d["gate_errors"]) < 10
        and d["tracking_mm"] < 20
        and d["height_error_mm"] <= 15
        and d["landing_mm"] < 25
        and d["final_z_mm"] < 5
    )


def aggregate(group):
    ds = [x["d"] for x in group]
    n = len(ds)
    mode = ds[0]["mode"]

    def flat(k):
        return [r for a in group for r in a[k]]

    f, q, u, p, s = map(flat, ["f", "q", "u", "p", "s"])
    gap = np.array([v for d in ds for v in d["gaps"]])
    late = np.array([v for d in ds for v in d["late_ms"]])
    vis = span(f, "end", "due")
    tt = span(q, "first", "sent").reshape(n, 3)
    margins = (
        np.array(
            [
                [
                    x["d"]["start"] + t - float(z["first"])
                    for t, z in zip([3.5, 7.3, 9.5], x["q"])
                ]
                for x in group
            ]
        )
        * 1000
    )

    def metric(k):
        vals = [v[k] for v in s if v[k] != None]
        return mean(vals) if vals else None

    result = dict(
        mode=mode,
        n=n,
        success=sum(d["success"] and d["choices"] == "ABA" for d in ds),
        correct=sum(v == w for d in ds for v, w in zip(d["choices"], "ABA")),
        landing=pct([d["landing_mm"] for d in ds], 100),
        wall_ms=mean([(d["finish"] - d["begin"]) * 1000 for d in ds]),
        frames=len(f),
        fps=mean([300 / (float(x["f"][-1]["end"]) - x["d"]["start"]) for x in group]),
        v50=pct(vis, 50),
        v99=pct(vis),
        vmax=pct(vis, 100),
        capture99=pct(span(f, "end", "captured")),
        service99=pct(span(f, "end", "start")),
        vlate=int(sum(vis > 40)),
        vpct=mean((vis > 40) * 100),
        c99=pct(gap),
        c999=pct(gap, 99.9),
        cmax=pct(gap, 100),
        over10=int(sum(gap > 10)),
        behind5=int(sum(late > 5)),
        late99=pct(late),
        first_ms=mean(tt[:, 0]),
        next_ms=mean(tt[:, 1:]),
        ttft=mean(tt),
        gen_ms=mean(span(q, "end", "sent")),
        decode_tps=None if mode in "US" else mean(31000 / span(q, "end", "first")),
        q_miss=int((margins < 0).sum()),
        min_margin=pct(margins, 0),
        gate_max=pct([v for d in ds for v in d["gate_wait_ms"]], 100),
        asr_ms=mean(span(u, "end", "sent")),
        prefill=int((n * 1536 - sum(col(q, "saved")) + len(p) * 416) / n),
        prime_ms=mean(span(p, "end", "start")) if p else 0,
        prime_lead=mean((col(q[::3], "sent") - col(p, "end")) * 1000) if p else 0,
        cpu=metric("cpu"),
        gpu=metric("gpu"),
        emc=metric("emc"),
        ram=metric("ram"),
        ram_peak=pct(col(s, "ram"), 100),
        temp=metric("temp"),
        samples=len(s),
    )

    if mode in "KLTW":
        pre = span([r for t in group for r in t["f"][:40]], "end", "due")
        result.update(
            pre_mean=mean(pre),
            pre99=pct(pre),
            pre_max=pct(pre, 100),
            pre_late=int(sum(pre > 40)),
            pre25=int(sum(pre > 25)),
            pre_step=mean([sum(col(t["chunks"], "wall")) for t in group]),
            pre_wait=mean([sum(col(t["chunks"], "planned_wait")) for t in group]),
            pre_headroom=pct((col(q[::3], "sent") - col(p, "end")) * 1000, 0),
            pre_sizes="/".join(
                map(str, sorted({int(b["n"]) for t in group for b in t["chunks"]}))
            ),
        )
    return result


def main(root):
    frames, language, voice, prime = [
        read(root, k) for k in ("frames", "language", "voice", "prime")
    ]
    blocks = read(root, "chunks") if (root / "chunks.csv").exists() else []
    telemetry = samples(root)
    trials = []
    files = sorted(root.glob("*-?.json"))
    assert len(files) > 0
    for file in files:
        d = json.loads(file.read_text(encoding="utf8"))
        ident = file.stem
        assert d["trial"] == ident
        f, q, u, p = (
            [r for r in src if r["trial"] == ident]
            for src in (frames, language, voice, prime)
        )
        chunks = [r for r in blocks if r["trial"] == ident]
        verify(d, f, q, u, p, chunks)
        s = [a for a in telemetry if d["begin"] <= a["t"] <= d["finish"]]
        assert len(s) >= 70, "check tegrastats coverage"
        trials.append(dict(d=d, f=f, q=q, u=u, p=p, s=s, chunks=chunks))
    assert (
        len({x["d"]["mode"] in "KLTW" for x in trials}) == 1
    ), "use separate directories for camera schedules"
    trials.sort(key=lambda x: x["d"]["begin"])
    assert (
        len(frames) == len(trials) * 300
        and len(language) == len(voice) == len(trials) * 3
    )
    assert len(prime) == sum(a["d"]["mode"] in "EIJUPSKLTW" for a in trials)
    assert all(a["d"]["finish"] < b["d"]["begin"] for a, b in zip(trials, trials[1:]))
    summary = []
    traces = []
    individual = []
    for mode in "ABCDEIJUPSKLTW":
        group = [x for x in trials if x["d"]["mode"] == mode]
        if not group:
            continue
        row = aggregate(group)
        summary.append(row)
        print(
            mode,
            *(
                str(row[k])
                for k in "n success v99 capture99 vpct c99 cmax first_ms next_ms q_miss gate_max cpu gpu emc ram".split()
            )
        )
        for run, x in enumerate(group):
            d = x["d"]
            trace = dict(
                trial=d["trial"],
                run=run,
                mode=mode,
                vision=span(x["f"], "end", "due").round(2).tolist(),
                control=np.asarray(d["gaps"]).round(3).tolist(),
                jobs=[
                    [
                        round((float(j[k]) - d["start"]) * 1000, 2)
                        for k in ["sent", "first", "end"]
                    ]
                    for j in x["q"]
                ],
                prime=[
                    [
                        round((float(j[k]) - d["start"]) * 1000, 2)
                        for k in ["start", "end"]
                    ]
                    for j in x["p"]
                ],
            )
            traces.append(trace)
            individual.append(
                dict(trial=d["trial"], begin=d["begin"], **aggregate([x]))
            )
    write(root, "trials", sorted(individual, key=lambda x: x["begin"]))
    write(root, "summary", summary)
    meta = dict(
        unique_paths=len({json.dumps(x["d"]["used"]) for x in trials}),
        unique_text=len(set(a["text"] for a in voice)),
        token_variants=[
            len(set(r["tokens"] for r in language if int(r["index"]) == i))
            for i in range(3)
        ],
        frames=len(frames),
        queries=len(language),
        runs=len(trials),
    )
    print(meta)
    (root / "summary.json").write_text(
        json.dumps(dict(metrics=summary, meta=meta), indent=2)
    )
    template = Path(__file__).with_name("multi_report.html")
    if template.exists() and [r["mode"] for r in summary] == list("ABCDE"):
        html = template.read_text(encoding="utf8").replace(
            "/*DATA*/", json.dumps([summary, traces, meta], allow_nan=False)
        )
        (root / "Multi.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
