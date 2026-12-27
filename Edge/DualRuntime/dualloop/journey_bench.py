"""Paired holdouts; history is frozen before either arm sees the validation seeds."""

from pathlib import Path
import os, time, platform, csv, json, argparse, sqlite3
from .longrun import chain, BranchPool, Memory, Journal


def main():
    from . import demo

    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--repeat", type=int, default=3)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    db = a.out / "tasks.db"
    j = Journal(db)
    m = Memory(
        db,
        "/".join(
            [
                platform.node(),
                demo.mj.__version__,
                os.getenv("CROWD_HEAD", "default"),
                "replay-v1",
            ]
        ),
    )
    pools = [None, BranchPool(1), BranchPool(2)]

    def run(tag, seed, version=0, workers=1, cache=None, budget=7):
        key = f"{tag}-{seed}"
        r = chain(
            demo,
            j,
            key,
            demo.order(seed, "持"),
            m,
            pools[workers],
            version,
            budget,
            failed=cache,
        )
        r.update(tag=tag, version=version, workers=workers)
        r["work"] = r["attempts"] + r["stats"].get("submitted", 0)
        with (a.out / "events.jsonl").open("a", encoding="utf8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(
            tag,
            seed,
            r["ok"],
            r["attempts"],
            r["work"],
            r["seconds"],
            r["stats"].get("skipped"),
            flush=True,
        )
        if r["stage"] not in (
            "vision",
            "grasp",
            "verified",
            "lost",
            "unverified",
            "placement",
            "done",
        ):
            raise RuntimeError(r["stage"])
        return {
            "ok": r["ok"],
            "attempts": r["work"],
            "unsafe": r["stage"] in ("lost", "unverified"),
        }

    try:
        for seed in [277, 815, 3, 811]:
            run("history", seed)
        v = m.freeze()
        base, trial = {}, {}
        for i, seed in enumerate([1109, 1223, 1138, 1186, 1117, 1119]):
            for name, target, ver in [("A0", base, 0), ("RSI", trial, v)][
                :: 1 if i % 2 == 0 else -1
            ]:
                target[seed] = run(name, seed, ver)
        decision = m.evaluate(v, base, trial)
        (a.out / "validation.json").write_text(
            json.dumps(
                dict(version=v, base=base, trial=trial, decision=decision), indent=2
            )
        )
        for i in range(a.repeat):
            for seed in [277, 815]:
                for tag, ver, n in [
                    ("off", 0, 1),
                    ("memory", v, 1),
                    ("parallel", 0, 2),
                    ("both", v, 2),
                ][:: 1 if i % 2 == 0 else -1]:
                    run(tag + str(i), seed, ver, n)
        failed = set()
        run("retry", 277, cache=failed, budget=1)
        run("retry", 277, cache=failed, budget=1)
    finally:
        pools[2].close()
        j.close()
        rows = [
            json.loads(s)
            for s in (a.out / "events.jsonl").read_text(encoding="utf8").splitlines()
        ]
        with (a.out / "scenes.csv").open("w", newline="") as f:
            w = csv.writer(f)
            fields = [
                "tag",
                "seed",
                "version",
                "workers",
                "ok",
                "attempts",
                "work",
                "seconds",
                "stage",
            ]
            w.writerow(fields + ["stats"])
            for r in rows:
                w.writerow([r[k] for k in fields] + [json.dumps(r["stats"])])


if __name__ == "__main__":
    main()
