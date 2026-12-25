"""Compare task completion and the actual action decision; use the same frame budget."""

import json, sys, re, sqlite3
from pathlib import Path
import numpy as np
import multi_report as m


def load_probe(path):
    timing = m.read(path, "timing")
    a, b = [[x for x in timing if int(x["narrow"]) == v] for v in (0, 1)]
    assert len(a) == len(b) == 24
    assert all(
        (x["rep"], x["score_a"], x["score_b"]) == (y["rep"], y["score_a"], y["score_b"])
        for x, y in zip(a, b)
    )
    first, second = m.col(a, "ms"), m.col(b, "ms")
    stats = dict(
        full=m.mean(first),
        pair=m.mean(second),
        median=m.pct(first - second, 50),
        wins=int(sum(first > second)),
        n=len(a),
    )
    db = path / "head.sqlite"
    if db.exists():
        with sqlite3.connect(db) as conn:
            layers = []
            for start, end, tag in conn.execute(
                "select start,end,text from NVTX_EVENTS where text in ('pair','full') order by start"
            ):
                records = list(
                    conn.execute(
                        """select s.value,k.gridX,k.end-k.start from CUPTI_ACTIVITY_KIND_KERNEL k
                    join StringIds s on k.shortName=s.id where k.start>=? and k.end<=?""",
                        (start, end),
                    )
                )
                head = [x for x in records if x[0] == "mul_mat_vec_q"]
                assert len(head) == 1 and head[0][1] == (
                    248320 if tag == "full" else 2
                ), head
                layers.append(
                    dict(
                        variant=tag,
                        grid=head[0][1],
                        head_ms=head[0][2] * 1e-6,
                        wall_ms=(end - start) * 1e-6,
                        kernels=len(records),
                    )
                )
        assert len(layers) == 4
        m.write(path, "projection", layers)
        for tag in ("full", "pair"):
            stats[tag + "_kernel"] = round(
                float(np.mean([r["head_ms"] for r in layers if r["variant"] == tag])), 6
            )
    print("probe", stats)
    return stats


def power(path):
    # Board-level rail includes GPU and SoC. Use instantaneous, not cumulative mean.
    vals = []
    for line in (path / "device.log").read_text().splitlines():
        p = re.search(r"VDD_GPU_SOC (\d+)mW", line)
        if p:
            vals.append([float(line.split()[0]), float(p[1]) / 1000])
    return np.array(vals)


def main(root, probe=None):
    m.main(root)
    info = json.loads((root / "summary.json").read_text())
    lang = m.read(root, "language")
    heads = m.read(root, "heads")
    steps = m.read(root, "prefill_steps")
    trials = m.read(root, "trials")
    rail = power(root)
    assert len(heads) == len(trials) and len(steps) == 22 * len(trials)
    assert len(set(x["trial"] for x in heads)) == len(trials)
    by = {(r["trial"], r["index"]): r for r in lang}
    raws = []
    for trial in trials:
        ident = trial["trial"]
        mode = trial["mode"]
        head = next(x for x in heads if x["trial"] == ident)
        assert int(head["projected_pairs"]) == 3 * int(mode in "PS")
        assert int(head["decision_only"]) == int(mode in "US")
        g = [x for x in steps if x["trial"] == ident]
        for query in range(-1, 3):
            items = [x for x in g if int(x["query"]) == query]
            assert list(m.col(items, "pos")) == list(
                range(0, 416, 32) if query < 0 else range(416, 512, 32)
            )
        assert all(
            int(x["n"]) == 32 and int(x["state_only"]) == int(int(x["pos"]) != 480)
            for x in g
        )
        q = [x for x in lang if x["trial"] == ident]
        ref = [by[(ident[:-1] + "I", x["index"])] for x in q]
        score = sum(x["margin"] == y["margin"] for x, y in zip(q, ref))
        decisions = sum(x["choice"] == y["choice"] for x, y in zip(q, ref))
        matched = sum(x["tokens"] == y["tokens"] for x, y in zip(q, ref))
        d = json.loads((root / (ident + ".json")).read_text())
        watts = None
        if len(rail):
            samples = rail[(rail[:, 0] >= d["begin"]) & (rail[:, 0] <= d["finish"]), 1]
            if len(samples):
                watts = m.mean(samples)
        raws.append(
            dict(
                trial=ident,
                mode=mode,
                decision_ms=float(trial["ttft"]),
                request_ms=float(trial["gen_ms"]),
                last_ms=m.mean([float(x["ms"]) for x in g if int(x["pos"]) == 480]),
                tail_ms=m.mean(m.span(q, "end", "first")),
                scores=score,
                decisions=decisions,
                same_text=matched if mode in "IP" else None,
                gpu_soc_w=watts,
                start=d["start"],
                gpu=float(trial["gpu"]),
                emc=float(trial["emc"]),
                v99=float(trial["v99"]),
                jobs=[
                    [
                        (float(x[k]) - d["start"]) * 1000
                        for k in ("sent", "first", "end")
                    ]
                    for x in q
                ],
            )
        )
    result = []
    for row in info["metrics"]:
        mode = row["mode"]
        group = [d for d in raws if d["mode"] == mode]
        assert len(group) == len(trials) // 4

        def avg(k):
            a = [d[k] for d in group if d[k] != None]
            return m.mean(a) if a else None

        result.append(
            dict(
                **row,
                last_ms=avg("last_ms"),
                tail_ms=avg("tail_ms"),
                gpu_soc_w=avg("gpu_soc_w"),
                scores=sum(d["scores"] for d in group),
                decisions=sum(d["decisions"] for d in group),
                text=sum(d["same_text"] for d in group) if mode in "IP" else None
            )
        )
        print(
            mode,
            *(
                result[-1][k]
                for k in (
                    "last_ms",
                    "tail_ms",
                    "ttft",
                    "gen_ms",
                    "scores",
                    "decisions",
                    "text",
                    "gpu_soc_w",
                )
            )
        )
    assert [r["mode"] for r in result] == list("IUPS")
    m.write(root, "actions", result)
    m.write(
        root,
        "action_trials",
        [{k: v for k, v in r.items() if k != "jobs"} for r in raws],
    )
    report = [result, raws, info["meta"], load_probe(probe) if probe else {}]
    template = Path(__file__).with_name("action_report.html")
    if template.exists():
        html = template.read_text(encoding="utf8").replace(
            "/*DATA*/", json.dumps(report, allow_nan=False)
        )
        (root / "Actions.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
