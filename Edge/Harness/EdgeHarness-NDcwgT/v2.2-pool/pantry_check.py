"""Verify all symbolic layouts, then validate the submitted physical traces."""

from itertools import permutations
from pathlib import Path
import json, sys
from pantry import START, ORDER, moves, Kitchen, SLOTS, mj
from pantry_view import View, scan
from multi_report import read, span, pct, mean, np, col, write


def check_planner():
    for layout in permutations(START):
        for order in ORDER:
            state = list(layout)
            jobs = moves(layout, order)
            assert len(jobs) <= 4
            for item, src, dst in jobs:
                assert state[src] == item and state[dst] is None
                state[dst], state[src] = item, None
            assert state == list(order) + [None]
    print("144 planning cases passed")
    r = Kitchen()
    view = View(r)
    try:
        for layout in permutations(START):
            for i in range(3):
                r.d.joint(f"free{i}").qpos[1] = SLOTS[layout.index(i)]
            mj.mj_forward(r.m, r.d)
            assert scan(view.render()) == layout
        try:
            scan(np.zeros((540, 800, 3), dtype=np.uint8))
        except ValueError:
            pass
        else:
            raise AssertionError("empty frame accepted")
    finally:
        view.close()
    print("24 visual layouts and missing-frame guard passed")


def verify(root):
    config = json.loads((root / "plan.json").read_text(encoding="utf8"))
    jobs = moves(config["layout"], config["target"][:3])
    states = json.loads((root / "moves.json").read_text(encoding="utf8"))
    tables = {
        name: read(root, name)
        for name in ["frames", "heads", "runtime", "language", "voice", "prime"]
    }
    assert len(states) == len(jobs) * len(config["modes"])
    output = []
    for mode in config["modes"]:
        observed = config["layout"].copy()
        rows = [d for d in states if d["mode"] == mode]
        assert len(rows) == len(jobs)
        for i, ((item, src, dst), d) in enumerate(zip(jobs, rows)):
            assert d["trial"] == f"{i}-{mode}" and [d["item"], d["src"], d["dst"]] == [
                item,
                src,
                dst,
            ]
            assert (
                d["ok"]
                and d["both"]
                and d["release"]
                and d["carry_mm"] > 180
                and d["error_mm"] < 25
            )
            assert max(d["drift_mm"], d["clutter_mm"]) < 5
            assert (
                d["choices"]
                == ("A" if src < 2 else "B") + ("A" if dst < src else "B") + "A"
            )
            observed[dst], observed[src] = observed[src], None
            assert d["observed"] == observed
            poses = np.load(root / (d["trial"] + ".npy"))
            assert poses.shape[0] == 300 and np.isfinite(poses).all()
            f, h, r, q, u, p = (
                [v for v in table if v["trial"] == d["trial"]]
                for table in tables.values()
            )
            assert len(r) == len(h) == len(p) == 1 and len(u) == len(q) == 3
            assert int(r[0]["granted"]) == int(r[0]["returned"]) == 307 * (mode != "X")
            assert int(r[0]["direct_frames"]) == 300 * (mode != "X")
            assert int(h[0]["projected_pairs"]) == 3 * (mode != "X")
            assert all(
                len(x["tokens"].split(":")) == (1 if mode == "G" else 32) for x in q
            )
            assert "".join(x["choice"] for x in q) == d["choices"]
            assert list(col(f, "seq")) == list(range(300))
            assert np.all(col(f, "end")[:-8] < col(f, "ready")[8:])
        assert observed == config["target"]
        f, q = (
            [v for v in tables[k] if v["trial"].endswith(mode)]
            for k in ("frames", "language")
        )
        latency = span(f, "end", "due")
        entry = dict(
            mode=mode,
            moves=len(jobs),
            frames=len(f),
            vision_p99=pct(latency),
            late_frames=int(sum(latency > 40)),
            action_ms=mean(span(q, "first", "sent")),
            request_ms=mean(span(q, "end", "sent")),
            max_error_mm=max(d["error_mm"] for d in rows),
            max_clutter_mm=max(d["clutter_mm"] for d in rows),
        )
        output.append(entry)
        print(entry)
    write(root, "pantry_metrics", output)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    check_planner()
    for root in sys.argv[1:]:
        verify(Path(root))
