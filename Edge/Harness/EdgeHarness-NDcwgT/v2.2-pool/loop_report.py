"""Check all execution gates and compare paired trials. No MuJoCo needed."""

from pathlib import Path
import csv, json, sys
import numpy as np


def verify(d):
    moving = d["change"]
    mode = d["mode"]
    assert (
        not d["quick"]
        and len(d["gaps"]) == d["steps"] - 1
        and d["steps"] == 2400 + d["wait_steps"]
    )
    assert d["target_mm"] == (-16 if moving else 28)
    moves = [e for e in d["trace"] if e["op"] == "move"]
    assert len(moves) == len(d["used"]) == len(d["gate_errors"]) == 5
    assert (
        [m["goal"] for m in moves]
        == [p[0] for p in d["used"]]
        == [28, 0, -28, 0, d["target_mm"]]
    )
    assert [m["version"] for m in moves] == [0, 0, 0, 0, int(moving)]
    assert d["invalidated"] == int(moving and mode != "A")
    if moving:
        event = next(e for e in d["trace"] if e["op"] == "target_changed")
        assert event["tick"] == 1460 and event["t_ms"] < moves[-1]["t_ms"]
        assert any(
            j["edge"] == 4
            and j["version"] == 1
            and j["submit_ms"] >= event["t_ms"]
            and j["end_ms"] <= moves[-1]["t_ms"]
            for j in d["jobs"]
        )
    assert d["calls"] == len(d["jobs"]) + 1
    assert d["calls"] + d["hits"] == 6 + d["invalidated"]
    assert all(j["submit_ms"] <= j["start_ms"] <= j["end_ms"] for j in d["jobs"])
    assert d["success"] == (
        d["bilateral"]
        and d["released"]
        and max(d["gate_errors"]) < 10
        and d["tracking_mm"] < 20
        and d["height_error_mm"] <= 15
        and d["landing_mm"] < 25
        and d["final_z_mm"] < 5
    )
    d["valid_hits"] = d["hits"] - int(moving and mode in "BD")
    d["cpu_ms"] = d["main_cpu_ms"] + d["plan_cpu_ms"]
    d["blocked_ms"] = d["start_ms"] + d["wait_ms"]
    d["ready_margin_ms"] = min(
        (
            m["t_ms"] - j["end_ms"]
            for m in moves
            for j in d["jobs"]
            if j["edge"] == m["edge"] and not j["invalid"]
        ),
        default=0,
    )


def main():
    root = Path(sys.argv[1])
    data = [json.loads(f.read_text()) for f in sorted(root.glob("*-?-?.json"))]
    assert data
    for d in data:
        verify(d)
    n = len(set(d["rep"] for d in data))
    assert n * 8 == len(data)
    for moving in (False, True):
        group = [d for d in data if d["change"] == moving]
        assert len({json.dumps(t["used"]) for t in group}) == 1
        for rep in range(n):
            same = [t for t in group if t["rep"] == rep]
            assert sorted(t["mode"] for t in same) == list("ABCD")
    metrics = []
    for change in [False, True]:
        for mode in "ABCD":
            g = [d for d in data if d["change"] == change and d["mode"] == mode]
            gap = [t for d in g for t in d["gaps"]]
            row = dict(
                change=change,
                mode=mode,
                runs=len(g),
                passed=sum(d["success"] for d in g),
            )
            for k in [
                "elapsed_ms",
                "start_ms",
                "wait_ms",
                "blocked_ms",
                "calls",
                "valid_hits",
                "cpu_ms",
                "plan_cpu_ms",
                "motion_ms",
            ]:
                row[k] = round(float(np.mean([t[k] for t in g])), 3)
            row.update(
                peak_kib=max(d["peak_bytes"] for d in g) / 1024,
                p99_ms=round(float(np.percentile(gap, 99)), 3),
                over10=sum(v > 10 for v in gap),
                max_gap_ms=max(gap),
                discarded=sum(d["invalidated"] for d in g),
                max_landing_mm=max(d["landing_mm"] for d in g),
            )
            metrics.append(row)
            print(
                mode,
                int(change),
                *[
                    row[k]
                    for k in (
                        "passed",
                        "elapsed_ms",
                        "start_ms",
                        "wait_ms",
                        "plan_cpu_ms",
                        "cpu_ms",
                        "p99_ms",
                        "over10",
                        "peak_kib",
                        "max_landing_mm",
                    )
                ]
            )
    (root / "summary.json").write_text(json.dumps(metrics, indent=2))
    keys = [k for k, v in data[0].items() if not isinstance(v, list)]
    with (root / "trials.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(data)
    for d in data:
        del d["gaps"]
    template = Path(__file__).with_name("loop_report.html")
    if template.exists():
        (root / "Loop.html").write_text(
            template.read_text(encoding="utf8").replace(
                "/*DATA*/", json.dumps([metrics, data])
            ),
            encoding="utf8",
        )


if __name__ == "__main__":
    main()
