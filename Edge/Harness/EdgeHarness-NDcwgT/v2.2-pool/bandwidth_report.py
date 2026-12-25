"""Combine time-aligned EMC and runtime events without converting counters to GB/s."""

import csv, json, re, sys
from pathlib import Path
import numpy as np


def mean(a):
    return round(float(np.mean(a)), 3)


def p99(a):
    return round(float(np.percentile(a, 99)), 2)


def trials(folder):
    root = Path((folder / "dir").read_text().strip())
    stats = json.loads((root / "summary.json").read_text())
    assert set(stats) == {f"{s}-{k}" for s in range(3) for k in "em"}
    for scene in range(3):
        assert stats[f"{scene}-e"]["action"] == stats[f"{scene}-m"]["action"]
    readings = []
    for line in (folder / "emc.log").read_text().splitlines():
        m = re.search(r"EMC_FREQ (\d+)%@(\d+)", line)
        if m:
            readings.append((float(line.split()[0]), int(m[1]), int(m[2])))
    # Older trials had the same sharing policy without the warp kernel.
    for scene in range(3):
        warp = stats[f"{scene}-m"].get("warp_rgb", False)
        for mode in "em":
            stats[f"{scene}-{mode}"]["paired_warp"] = warp
    for line in (root / "events.txt").read_text().splitlines():
        a = line.split()
        if not a:
            continue
        if a[0] == "TRIAL":
            t = stats[a[1]]
            t.update(vision=[], age=[], calls=[], seq=[], schedule=[], q=[], pred=[])
        elif len(a) == 7:
            if a[1] == "W":
                assert int(a[5]) == t["readers"]
                t["age"].append(float(a[3]))
                t["calls"].append(int(a[4]))
                t["seq"].append(int(a[6]))
                t["schedule"].append(int(a[2]))
            elif a[1] == "V":
                assert int(a[6]) == t["seq"][-1] and int(a[2]) == t["schedule"][-1]
                t["vision"].append(float(a[3]) - int(a[2]))
            elif a[1] == "Q":
                t["q"].append(float(a[5]))
            elif a[1] == "F":
                t["pred"].append(float(a[3]) - int(a[2]))
    for tag, t in stats.items():
        seq = t["seq"]
        trace = [
            (v, h) for ts, v, h in readings if t["start_mono"] <= ts <= t["end_mono"]
        ]
        t["batch"] = folder.name
        t["emc"] = [v for v, h in trace]
        t["mhz"] = [h for v, h in trace]
        t["camera"] = np.loadtxt(root / (tag + "-camera.csv")).tolist()
        t["gap"] = np.loadtxt(root / (tag + "-gaps.csv"), delimiter=",", skiprows=1)[
            :, 1
        ].tolist()
        assert len(trace) > 90 and t["frame_drops"] == 0 and min(t["age"]) > 0
        assert len(t["vision"]) == len(t["calls"]) == len(seq) == t["V"]["n"]
        assert len(t["q"]) == 2 and len(t["pred"]) == 4 and t["S"]["n"] == 3
        assert t["Q"]["cached_tokens"] == [0, 416]
        assert seq == sorted(seq) and t["V"]["unique_frames"] == len(set(seq))
        assert t["pool"]["leases"] == t["pool"]["returned"] == sum(t["calls"]) + 9
        assert len(t["gap"]) == 2400 and t["camera_frames"] == len(t["camera"])
        if t["mode"] == "m":
            assert t["direct_frames"] == len(t["camera"])
            assert t["calls"] == [int(a != b) for a, b in zip(seq, [0] + seq)]
        else:
            assert not t["direct_frames"] and all(x == t["readers"] for x in t["calls"])
        yield t


def aggregate(group):
    def series(k):
        return [x for t in group for x in t[k]]

    def field(k):
        return [t[k] for t in group]

    v = series("vision")
    n = group[0]["readers"]
    wall = sum(field("wall_s"))
    emc = series("emc")
    mhz = series("mhz")
    unique = sum(t["V"]["unique_frames"] for t in group)
    calls = sum(series("calls"))
    return dict(
        warp_pair=group[0]["paired_warp"],
        readers=n,
        mode="D" if group[0]["mode"] == "e" else "E",
        runs=len(group),
        ok=sum(field("success")),
        batches=len(v),
        requests=n * len(v),
        executions=calls,
        unique_frames=unique,
        unique_fps=round(unique / wall, 2),
        skips=sum(t["V"]["skipped"] for t in group),
        late33=sum(x > 33 for x in v),
        batch_p99_ms=p99(v),
        age_p99_ms=p99(series("age")),
        ctrl_p99_ms=p99(series("gap")),
        camera_p99_ms=p99(series("camera")),
        ctrl_over20=sum(x > 20 for x in series("gap")),
        q_first_ms=mean(series("q")),
        pred_ms=mean(series("pred")),
        pred_late=sum(x > 1500 for x in series("pred")),
        cpu_pct=mean(field("cpu_avg_pct")),
        gpu_pct=mean(field("gpu_avg_pct")),
        cores=mean(field("process_cpu_cores")),
        ram_peak_mb=max(field("ram_peak_mb")),
        emc_n=len(emc),
        emc_pct=mean(emc),
        emc_p99_pct=p99(emc),
        emc_mhz=mean(mhz),
        emc_at3199_pct=mean([100 * (f == 3199) for f in mhz]),
        camera_frames=len(series("camera")),
        direct=sum(field("direct_frames")),
        logical_copy_MB=round(
            (len(series("camera")) - sum(field("direct_frames")))
            * 2
            * 800
            * 540
            * 3
            / 1e6,
            2,
        ),
        wall_s=round(wall, 3),
    )


def main():
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True, parents=True)
    rows = [t for a in sys.argv[2:] for t in trials(Path(a))]
    assert len(set((t["batch"], t["scene"], t["mode"]) for t in rows)) == len(rows)
    summary = []
    for n, warp in sorted(
        set((t["readers"], t["paired_warp"]) for t in rows), reverse=True
    ):
        for k in "em":
            d = aggregate(
                [
                    t
                    for t in rows
                    if t["readers"] == n and t["mode"] == k and t["paired_warp"] == warp
                ]
            )
            summary.append(d)
            print(d)
    with (out / "trials.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["batch", "scene", "order", *summary[0]])
        for t in rows:
            w.writerow([t["batch"], t["scene"], t["order"], *aggregate([t]).values()])
    (out / "metrics.json").write_text(json.dumps(summary, indent=2))
    transfer = Path("runs/transfer.csv")
    micro = []
    if transfer.exists():
        a = np.loadtxt(transfer, skiprows=1, delimiter=",")
        for k in (1, 4):
            medians = []
            for opt in (0, 1):
                samples = a[(a[:, 0] == k) & (a[:, 2] == opt), -1]
                assert len(samples) == 10
                medians.append(round(float(np.median(samples)), 2))
            micro.append([k, *medians])
    details = [dict(batch=t["batch"], scene=t["scene"], **aggregate([t])) for t in rows]
    page = Path(__file__).with_name("bandwidth_report.html")
    if page.exists():
        payload = json.dumps([summary, micro, details]).replace("</", "<\\/")
        (out / "Bandwidth.html").write_text(
            page.read_text(encoding="utf8").replace("/*DATA*/", payload),
            encoding="utf8",
        )


if __name__ == "__main__":
    main()
