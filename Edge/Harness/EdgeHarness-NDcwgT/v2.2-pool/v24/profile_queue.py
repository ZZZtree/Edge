from pathlib import Path
import numpy as np, json, csv, sqlite3, ast, re, statistics

base = Path(__file__).parent
db = sqlite3.connect(base / "episodes.sqlite")


def report(name):
    root = base / name
    steps = [json.loads(x) for x in (root / "steps.jsonl").read_text().splitlines()]
    assert len(steps) == 4 and all(
        s["ok"] and s["observed"] == s["task"]["next"] for s in steps
    )
    assert [s["task"]["id"] for s in steps] == [1, 1, 2, 2]
    t = np.array([np.loadtxt(root / (s["trial"] + ".timing")) * 1000 for s in steps])
    assert t.shape == (4, 2400)
    gaps = np.diff(t, axis=1)
    delays = t - np.arange(2400) * 5
    demo = base / ("demo1.log" if name == "live1" else name + ".demo")
    acks = [
        ast.literal_eval(line.split(" ", 1)[1])["roundtrip_ms"]
        for line in demo.read_text().splitlines()
        if line.startswith(("add ", "cancel ", "modify ", "pause ", "resume "))
    ]
    assert len(acks) == 8
    lang = list(csv.DictReader((root / "language.csv").open()))
    assert len(lang) == 12
    lat = [1000 * (float(x["first"]) - float(x["sent"])) for x in lang]
    sync = cores = miss = 0
    for step in steps:
        system, syncrow, *_ = csv.reader((root / (step["trial"] + ".load")).open())
        cores += float(system[3]) / 4
        sync += int(syncrow[2])
        miss += int(syncrow[3])
    assert sync + miss == 11520
    samples = [
        json.loads(x) for x in (base / (name + ".jsonl")).read_text().splitlines()
    ]
    active = [
        x for x in samples if steps[0]["start"] <= x["time"] < steps[-1]["start"] + 12
    ]

    def peak(group, k):
        return max(x.get(group, {}).get(k, 0) for x in active)

    gpu = np.mean([int(re.search(r"GR3D_FREQ (\d+)", x["soc"])[1]) for x in active])
    events = list(
        db.execute(
            "select task,kind,detail from events where session=? order by rowid",
            (name,),
        )
    )
    assert [
        (i, k) for i, k, d in events if k in ("completed", "blocked", "cancelled")
    ] == [(3, "cancelled"), (4, "blocked"), (1, "completed"), (2, "completed")]
    return dict(
        run=name,
        ack_median_ms=statistics.median(acks),
        ack_max_ms=max(acks),
        ahead=sum(x["task"]["ahead"] for x in steps),
        switch_ms=(steps[2]["start"] - steps[1]["start"] - steps[1]["seconds"]) * 1000,
        decision_ms=np.mean(lat),
        ctrl99_ms=np.percentile(gaps, 99),
        max_gap_ms=gaps.max(),
        late5=int(sum((delays > 5).flat)),
        sensor_cores=cores,
        unmatched=miss,
        sim_RSS_MiB=peak("sim", "VmRSS") / 1024,
        sim_threads=peak("sim", "Threads"),
        worker_threads=peak("worker", "Threads"),
        GPU_pct=gpu,
        elapsed_s=steps[-1]["start"] + steps[-1]["seconds"] - steps[0]["start"],
    )


if __name__ == "__main__":
    names = ["live1", "live2", "live3"]
    rows = [report(n) for n in names]
    for i in range(4):
        for n in names[1:]:
            for suffix in (".npy",):
                key = str(i) + "-G" + suffix
                assert np.array_equal(
                    np.load(base / n / key), np.load(base / names[0] / key)
                )

    def choices(n):
        return [x["choice"] for x in csv.DictReader((base / n / "language.csv").open())]

    assert choices("live1") == choices("live2") == choices("live3")
    with (base / "compare.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for row in rows:
            w.writerow(
                {k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()}
            )
