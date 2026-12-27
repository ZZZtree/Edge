"""Paired runs in the existing dualloop environment."""

from .paired_success import demo, fixture, Journal, run
from .object_events import parse
from pathlib import Path
import argparse, json, time


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--brain", action="store_true")
    p.add_argument("--cases", nargs="+", type=int, default=[6, 4, 9, 5])
    p.add_argument("--modes", nargs="+", default=["chain", "independent"])
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    j = Journal(args.out / "checkpoints.db")
    planner = demo.Brain() if args.brain else demo.replay
    try:
        with (args.out / "records.jsonl").open("x", encoding="utf8") as f:
            for n, i in enumerate(args.cases):
                scene, actions = fixture(i)
                if args.brain:
                    actions = actions[:2]
                for m, mode in enumerate(args.modes):
                    parts = [
                        "把"
                        + demo.CAT[t][0]
                        + {
                            "盘": "放到托盘上",
                            "盒": "放入盒子",
                            "持": "抬升10厘米并保持",
                        }[g]
                        for t, g in actions
                    ]
                    text = ("，然后" if mode == "chain" else "，").join(parts)
                    seq, deps = parse(text, demo.CAT)
                    assert seq == actions
                    origin = None
                    for flag in [False, True] if (m + n) % 2 == 0 else [True, False]:
                        demo.guard()
                        key = f"{n}-{i}-{mode}-{int(flag)}"
                        t0 = time.monotonic()
                        r = run(
                            277,
                            "pair",
                            seq,
                            planner,
                            j,
                            key,
                            mode,
                            True,
                            scene,
                            flag,
                            deps,
                        )
                        r.update(
                            prompt=text,
                            elapsed=time.monotonic() - t0,
                            enabled=flag,
                            case=i,
                        )
                        print(json.dumps(r, ensure_ascii=False), file=f, flush=True)
                        first = r["rows"][0]["result"]["pre_mm"]
                        if origin is None:
                            origin = first
                        assert first == origin
                        assert not any(
                            x["event"] == "prefetch_error" for x in r["events"]
                        )
                        print(key, r["ok"], [x["kind"] for x in r["lifecycle"]])
    finally:
        j.close()
        if args.brain:
            planner.close()


if __name__ == "__main__":
    main()
