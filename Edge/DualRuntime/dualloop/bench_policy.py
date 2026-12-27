"""PRBF CLI for replay, ab12 and continuous same-world simulation."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from .contracts import PRBFFlags
from .prbf import PolicyRuntime
from .telemetry import Telemetry


ABLATIONS = {
    "A0": ("none", "off"),
    "A1": ("P", "off"),
    "A2": ("B", "off"),
    "A3": ("R", "off"),
    "A4": ("none", "adaptive"),
    "A5": ("P,B,R", "off"),
    "A6": ("P,B,R", "fixed"),
    "A7": ("P,B,R", "adaptive"),
    "A8-no-P": ("B,R", "adaptive"),
    "A8-no-B": ("P,R", "adaptive"),
    "A8-no-R": ("P,B", "adaptive"),
}


def group_flags(name: str) -> tuple[str, str]:
    """Return the (flags, forecast) pair for the A0-A8 ablation matrix."""

    try:
        return ABLATIONS[name]
    except KeyError as exc:
        raise ValueError("unknown ablation group: " + name) from exc


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--suite",
        choices=("replay", "ab12", "same_world", "load", "perception"),
        required=True,
    )
    p.add_argument("--cache-ms",type=int,choices=(50,100,200),default=100)
    p.add_argument("--active",action="store_true",help="enable physical admission and live PRBF actions")
    p.add_argument("--flags", default="none")
    p.add_argument("--forecast", default="off")
    p.add_argument("--group", choices=tuple(ABLATIONS))
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--backend", choices=("replay", "brain"), default=None)
    p.add_argument("--direct", action="store_true",
                   help="A9: no Engine queues/workers; same physical execute")
    p.add_argument(
        "--load",
        choices=("single", "multi", "failure", "long_static"),
        default="single",
        help="A10 partial load cases (full GPU/memory/voice sweeps still TODO)",
    )
    return p


def _summary(run, result_path: Path):
    try:
        data = json.loads(result_path.read_text(encoding="utf8"))
    except (OSError, ValueError):
        return {"seconds": None, "rows": []}
    return {
        "seconds": data.get("seconds"),
        "rows": [
            {"status": r.get("status"), "stage": (r.get("result") or {}).get("stage")}
            for r in data.get("rows", [])
        ],
    }


def _run_one(demo, backend, orders, tag, out, flags, telemetry):
    old = demo.P
    demo.P = out
    try:
        demo.run(
            backend,
            orders,
            False,
            tag,
            policy=PolicyRuntime.build(flags, telemetry=telemetry),
            telemetry=telemetry,
        )
    finally:
        demo.P = old
    return _summary(demo, out / (tag + ".json"))


def run(args) -> int:
    import dualloop.demo as demo

    flag_text, forecast_text = (
        group_flags(args.group) if args.group else (args.flags, args.forecast)
    )
    if args.group and (args.flags != "none" or args.forecast != "off"):
        raise SystemExit("--group cannot be combined with --flags/--forecast")
    flags = PRBFFlags.from_cli(flag_text, forecast_text, shadow=not args.active)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.glob("*.events.jsonl")) or (out/"prbf_summary.json").exists():
        raise SystemExit("choose a new output directory")
    records = []
    started = time.monotonic()
    if args.suite == "same_world":
        from .same_world import exercise
        rows=[exercise(demo,flags,out,i) for i in range(max(1,args.repeat))]
        (out/"prbf_summary.json").write_text(json.dumps(dict(flags=flags.__dict__,records=rows),indent=2),encoding="utf8")
        return 0
    if args.suite == "perception":
        from .perception_bench import static_replay

        records = [static_replay(seed=815, frames=50, max_cache_ms=args.cache_ms, enabled=flags.perception,shadow_only=flags.shadow) for _ in range(max(1, args.repeat))]
        report = {
            "suite": args.suite,
            "group": args.group,
            "flags": flags.__dict__,
            "repeat": args.repeat,
            "records": records,
            "wall_s": round(time.monotonic() - started, 3),
        }
        (out / "prbf_summary.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
        )
        return 0
    if args.suite == "load":
        backend_name = args.backend or "replay"
        backend = demo.replay if backend_name == "replay" else demo.Brain()
        try:
            groups = {
                "single": ([demo.order(815)],),
                "multi": ([demo.order(815)] * 4,),
                "failure": ([demo.order(277)],),
                "long_static": ([demo.order(815, goal="观")] * 4,),
            }
            orders, = groups[args.load]
            for i in range(max(1, args.repeat)):
                tag = f"load_{args.load}_{i}"
                telemetry = Telemetry(out / (tag + ".events.jsonl"))
                try:
                    record = _run_one(
                        demo, backend, orders, tag, out, flags, telemetry
                    )
                finally:
                    telemetry.close()
                records.append({"tag": tag, "load": args.load, **record})
        finally:
            if backend_name == "brain":
                backend.close()
        report = {
            "suite": args.suite,
            "group": args.group,
            "load": args.load,
            "flags": flags.__dict__,
            "repeat": args.repeat,
            "records": records,
            "wall_s": round(time.monotonic() - started, 3),
        }
        (out / "prbf_summary.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
        )
        return 0
    if args.suite == "replay":
        backend_name = args.backend or "replay"
        backend = demo.replay if backend_name == "replay" else demo.Brain()
        try:
            for i in range(max(1, args.repeat)):
                tag = f"replay_{i}"
                telemetry = Telemetry(out / (tag + ".events.jsonl"))
                try:
                    if args.direct:
                        from .direct import run_direct

                        started = time.monotonic()
                        rows = run_direct(
                            [demo.order(277), demo.order(815)],
                            backend,
                            demo.execute,
                        )
                        record = {
                            "seconds": round(time.monotonic() - started, 3),
                            "rows": [
                                {"status": r["status"],
                                 "stage": (r.get("result") or {}).get("stage")}
                                for r in rows
                            ],
                        }
                    else:
                        record = _run_one(
                            demo, backend, [demo.order(277), demo.order(815)],
                            tag, out, flags, telemetry,
                        )
                finally:
                    telemetry.close()
                records.append({"tag": tag, **record})
        finally:
            if backend_name == "brain":
                backend.close()
    else:  # ab12
        backend_name = args.backend or "brain"
        backend = demo.replay if backend_name == "replay" else demo.Brain()
        try:
            if backend_name == "brain":
                from .skills import registry

                # Match dualloop.ab12 warm-up before timing the first batch.
                backend(registry().prompt("停止", 19))
            cases = [
                demo.order(n)
                for n in range(1080, 1107)
                if demo.sample(n)[3] in ("抬升", "右移")
            ]
            if len(cases) != 12:
                raise RuntimeError("ab12 needs exactly 12 fixed orders")
            for r in range(max(1, args.repeat)):
                if args.direct:
                    from .direct import run_direct

                    started = time.monotonic()
                    rows = run_direct(cases, backend, demo.execute)
                    tag = f"ab12_{r}_direct"
                    record = {
                        "seconds": round(time.monotonic() - started, 3),
                        "rows": [
                            {"status": x["status"],
                             "stage": (x.get("result") or {}).get("stage")}
                            for x in rows
                        ],
                    }
                    records.append({"tag": tag, **record})
                    continue
                for k in range(4):
                    group = cases[3 * k:3 * k + 3]
                    for serial in (k % 2 == 0, k % 2 != 0):
                        tag = f"ab12_{r}_{k}_{'serial' if serial else 'async'}"
                        telemetry = Telemetry(out / (tag + ".events.jsonl"))
                        old = demo.P
                        demo.P = out
                        try:
                            demo.run(
                                backend, group, serial, tag,
                                policy=PolicyRuntime.build(flags, telemetry=telemetry),
                                telemetry=telemetry,
                            )
                        finally:
                            demo.P = old
                            telemetry.close()
                        records.append({"tag": tag, **_summary(demo, out / (tag + ".json"))})
        finally:
            if backend_name == "brain":
                backend.close()

    report = {
        "suite": args.suite,
        "group": args.group,
        "direct": args.direct,
        "flags": flags.__dict__,
        "repeat": args.repeat,
        "records": records,
        "wall_s": round(time.monotonic() - started, 3),
    }
    # Preserve a deterministic summary even if a caller needs to inspect only
    # one policy run.
    (out / "prbf_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    return 0


def main(argv=None) -> int:
    return run(_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
