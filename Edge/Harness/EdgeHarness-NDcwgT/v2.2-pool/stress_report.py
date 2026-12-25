"""Validate matched carry experiments and build an offline report from raw records."""

from pathlib import Path
from collections import Counter
import argparse, re, json, csv
import numpy as np

MODES = "brioe"


def avg(data):
    assert data
    return round(float(np.mean(data)), 2)


def p99(data):
    return round(float(np.percentile(data, 99)), 2)


def load_trials(root):
    trials = json.loads((root / "summary.json").read_text())
    for line in (root / "events.txt").read_text().splitlines():
        f = line.split()
        if not f:
            continue
        if f[0] == "TRIAL":
            t = trials[f[1]]
            t.update(times=[], q=[], fore=[], watts=[], soc=[], temp=[])
        elif len(f) == 7 and f[1] == "V":
            t["times"].append([int(f[2]), round(float(f[3]) - float(f[2]), 4)])
        elif len(f) == 7 and f[1] == "Q":
            t["q"].append(float(f[5]))
        elif len(f) == 7 and f[1] == "F":
            t["fore"].append(round(float(f[3]) - float(f[2]), 4))
        elif " RAM " in line:
            powers = re.findall(
                r"(?:VDD_GPU_SOC|VDD_CPU_CV|VIN_SYS_5V0) (\d+)mW/", line
            )
            if len(powers) == 3:
                t["watts"].append(sum(map(int, powers)) / 1000)
            soc = re.search(r"VDD_GPU_SOC (\d+)mW/", line)
            if soc:
                t["soc"].append(int(soc[1]) / 1000)
            temp = re.search(r"tj@([\d.]+)C", line)
            if temp:
                t["temp"].append(float(temp[1]))
    captured = False
    for tag, t in trials.items():
        t["capture"] = (
            (root / "motion.png").exists() and t["scene"] == 1 and not captured
        )
        captured |= t["capture"]
        t["batch"] = root.name
        t["gap"] = np.loadtxt(root / (tag + "-gaps.csv"), delimiter=",", skiprows=1)[
            :, 1
        ].tolist()
        t["pub"] = np.loadtxt(root / (tag + "-publish.csv"), skiprows=1).tolist()
        assert len(t["times"]) == t["V"]["n"]
        assert sum(v > 33 for _, v in t["times"]) == t["V"]["late_33ms"]
        assert len(t["Dforecast"]["aux"]) == 4
        assert t["success"] == bool(
            t["bilateral"]
            and t["released"]
            and t["final_z_error_mm"] < 5
            and t["hold_max_error_mm"] <= 15
            and t["max_tracking_error_mm"] < 20
            and t["release_offset_mm"] < 25
        )
        assert sum(v > 1500 for v in t["fore"]) == t["over1500"]
        assert len(t["gap"]) == t["ctrl_steps"] == 2400
        assert len(t["fore"]) == t["F"]["n"] == 4
        assert len(t["q"]) == 2 and t["S"]["n"] == 3
        assert (
            t["pool"]["returned"]
            == t["pool"]["leases"]
            == (0 if t["mode"] in "br" else t["V"]["n"] + 9)
        )
        assert (
            t["frame_drops"] == 0 and abs(t["friction"] - t["contact_mu_min"]) < 0.001
        )
        assert t["force_ticks"] == sum(b - a for a, b, _ in t["action"]["pulses"])
        assert t["Q"]["cached_tokens"] == ([0, 0] if t["mode"] == "b" else [0, 416])
        assert t["watts"] and t["soc"] and t["temp"]
        yield t


def aggregate(group):
    def series(k):
        return [x for g in group for x in g[k]]

    def field(k):
        return [g[k] for g in group]

    def total(k):
        return sum(g["pool"][k] for g in group)

    v = [t for _, t in series("times")]
    c = series("gap")
    f = series("fore")
    return dict(
        runs=len(group),
        ok=sum(field("success")),
        n=len(v),
        vision=p99(v),
        late=sum(t > 33 for t in v),
        skip=sum(g["V"]["skipped"] for g in group),
        unique=sum(g["V"]["unique_frames"] for g in group),
        ctrl=p99(c),
        worst=round(max(c), 2),
        screenshot_stalls=sum(
            any(ms > 100 for ms in g["gap"][1250:1266]) and g["capture"] for g in group
        ),
        stalls=sum(v > 100 for v in c),
        long=sum(t > 20 for t in c),
        pub=p99(series("pub")),
        q=avg(series("q")),
        q1=avg([g["q"][0] for g in group]),
        q2=avg([g["q"][1] for g in group]),
        qtotal=avg([g["Q"]["avg_ms"] for g in group]),
        asr=avg([g["S"]["avg_ms"] for g in group]),
        pred=avg(f),
        pred99=p99(f),
        slow=sum(t > 1500 for t in f),
        predn=len(f),
        wait=p99([x for g in group for x in g["Dforecast"]["aux"]]),
        cpu=avg(field("cpu_avg_pct")),
        gpu=avg(field("gpu_avg_pct")),
        ram=max(field("ram_peak_mb")),
        cores=avg(field("process_cpu_cores")),
        rss=round(max(field("process_rss_sum_peak_mib")), 1),
        watts=avg(series("watts")),
        soc=avg(series("soc")),
        temp=max(series("temp")),
        leases=total("leases"),
        returned=total("returned"),
        queued=total("waited"),
        maxoff=max(field("release_offset_mm")),
        wall=avg(field("wall_s")),
        fb=max(field("max_feedback_gap_sim_ms")),
        release=sum(field("released")),
        bilateral=sum(field("bilateral")),
        steps=len(c),
        frames=len(series("pub")),
        samples=len(series("watts")),
        meanoff=avg(field("release_offset_mm")),
        maxz=max(field("final_z_error_mm")),
        err=max(field("hold_max_error_mm")),
        track=max(field("max_tracking_error_mm")),
    )


def cohort(folders):
    trials = [t for folder in folders for t in load_trials(Path(folder))]
    counts = Counter((g["scene"], g["mode"]) for g in trials)
    if (
        set(counts) != {(s, m) for s in range(3) for m in MODES}
        or len(set(counts.values())) != 1
    ):
        raise ValueError(f"Unbalanced trial counts: {counts}")
    data = {}
    for scene in (-1, 0, 1, 2):
        data[scene] = {}
        for k in MODES:
            group = [
                t
                for t in trials
                if (scene == -1 or t["scene"] == scene) and t["mode"] == k
            ]
            data[scene][k] = aggregate(group)
    print("Matched", len(trials), folders)
    for k, record in data[-1].items():
        print(k, record)
    return trials, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("folders", nargs="+")
    parser.add_argument(
        "--context",
        nargs="+",
        action="append",
        default=[],
        help="Additional matched runs in a different background environment",
    )
    args = parser.parse_args()
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    sets = [cohort(folders) for folders in [args.folders, *args.context]]
    flat = [g for trials, _ in sets for g in trials]
    assert len({(t["batch"], t["scene"], t["mode"]) for t in flat}) == len(flat)
    for scene in range(3):
        same = [g for g in flat if g["scene"] == scene]
        assert len({json.dumps(g["action"], sort_keys=True) for g in same}) == 1
    data = [d for _, d in sets]
    (out / "metrics.json").write_text(json.dumps(data, indent=2))
    raw = []
    with (out / "trials.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["context", "batch", "scene", "mode", "order", *data[0][-1]["b"]])
        for context, (trials, _) in enumerate(sets):
            for t in trials:
                w.writerow(
                    [
                        context,
                        t["batch"],
                        t["scene"],
                        t["mode"],
                        t["order"],
                        *aggregate([t]).values(),
                    ]
                )
                raw.append(
                    dict(
                        context=context,
                        batch=t["batch"],
                        scene=t["scene"],
                        mode=t["mode"],
                        order=t["order"],
                        ok=t["success"],
                        err=t["hold_max_error_mm"],
                        off=t["release_offset_mm"],
                        track=t["max_tracking_error_mm"],
                        times=t["times"],
                        fore=t["fore"],
                    )
                )
    template = Path(__file__).with_name("stress_report.html")
    if template.exists():
        (out / "Carry.html").write_text(
            template.read_text(encoding="utf-8").replace(
                "/*VALUES*/", json.dumps([data, raw]).replace("</", "<\\/")
            ),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
