"""Interleaved replay ablation. Run from the deployed portable root."""

import argparse, json, time
from pathlib import Path
from .bench_policy import ABLATIONS, main


def run(out, repeats, groups, suites):
    out = Path(out).resolve()
    out.mkdir(exist_ok=False, parents=True)
    from . import demo
    from .perception_bench import static_replay

    for i in range(repeats):
        for suite in suites:
            demo.guard()
            if suite == "perception":
                cases = [0, 50, 100, 200]
                for ttl in cases[:: (-1 if i % 2 else 1)]:
                    r = static_replay(enabled=bool(ttl), max_cache_ms=ttl or 100)
                    (out / f"p{i}_{ttl}.json").write_text(json.dumps(r))
                    print(i, ttl, r["actual_full_calls"], r["wall_s"], flush=True)
                continue
            names = groups if suite == "replay" else ["A0", "A2"]
            for name in names[:: (-1 if i % 2 else 1)]:
                d = out / f"{suite}_{i}_{name}"
                main(
                    [
                        "--suite",
                        suite,
                        "--group",
                        name,
                        "--active",
                        "--backend",
                        "replay",
                        "--output",
                        str(d),
                    ]
                )
                report = json.loads((d / "prbf_summary.json").read_text())
                if suite == "replay":
                    assert all(
                        r["status"] == "done" for r in report["records"][0]["rows"]
                    ), report
                print(i, suite, name, flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("output")
    a.add_argument("--repeat", type=int, default=3)
    a.add_argument("--groups", nargs="+", choices=ABLATIONS, default=list(ABLATIONS))
    a.add_argument(
        "--suites", nargs="+", default=["perception", "same_world", "replay"]
    )
    args = a.parse_args()
    run(args.output, args.repeat, args.groups, args.suites)
