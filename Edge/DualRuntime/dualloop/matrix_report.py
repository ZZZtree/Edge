"""Recompute paired replay statistics and retain each run separately."""

from pathlib import Path
import csv, json, sys
from collections import Counter
from statistics import mean


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def events(d):
    for f in d.glob("*.events.jsonl"):
        with f.open(encoding="utf8") as inp:
            for line in inp:
                yield json.loads(line)


def report(d):
    rows = []
    for path in sorted(d.glob("p*_*.json")):
        tag, ttl = path.stem.split("_")
        base = read(d / (tag + "_0.json"))
        r = read(path)
        assert len(r["positions"]) == len(base["positions"])
        delta = max(
            abs(x - y)
            for a, b in zip(r["positions"], base["positions"])
            for x, y in zip(a, b)
        )
        rows.append(
            dict(
                group="ttl" + ttl,
                run=tag,
                seconds=r["wall_s"],
                full=r["actual_full_calls"],
                max_mm=1000 * delta,
            )
        )
    for path in sorted(d.glob("replay_*_*")):
        _, run, group = path.name.split("_")
        r = read(path / "prbf_summary.json")["records"][0]
        es = list(events(path))
        counts = Counter(e.get("scheduler_event", e["event"]) for e in es)
        assert len(r["rows"]) == 2 and all(x["status"] == "done" for x in r["rows"])
        rows.append(
            dict(
                group=group,
                run=run,
                seconds=r["seconds"],
                done=len(r["rows"]),
                hits=counts["scratch_hit"],
                released=counts["scratch_release"],
                fallback=sum(
                    "insufficient_samples" in e.get("plan", {}).get("reason", "")
                    for e in es
                    if e.get("scheduler_event") == "forecast_preview"
                ),
                reuse=sum(e.get("action") == "reuse" for e in es),
            )
        )
    for path in sorted(d.glob("same_world_*_*")):
        r = read(path / "prbf_summary.json")["records"][0]
        print(path.name, r[1]["attempts"], r[1]["admission"], r[2].get("committed"))
    with (d / "runs.csv").open("w", encoding="utf8", newline="") as f:
        out = csv.DictWriter(
            f, fieldnames=sorted(set().union(*(r.keys() for r in rows)))
        )
        out.writeheader()
        out.writerows(rows)
    for tag in sorted({r["group"] for r in rows}):
        runs = [r for r in rows if r["group"] == tag]
        print(
            tag,
            len(runs),
            round(mean(r["seconds"] for r in runs), 4),
            {
                k: sum(r[k] for r in runs)
                for k in runs[0]
                if k not in ("group", "seconds", "run", "max_mm")
            },
            max(r.get("max_mm", 0) for r in runs),
        )


if __name__ == "__main__":
    for d in sys.argv[1:]:
        report(Path(d))
