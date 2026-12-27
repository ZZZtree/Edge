"""Matched simulation. Same objects, initial poses, goals and controller across arms."""

import argparse, json, time
from pathlib import Path
from .continuous import demo, Journal, run


def fixture(index):
    # A and B are shared. Third body is a distractor for 2-item workloads.
    layouts = [
        (277, 815, 102, [-100, -200, 0]),
        (277, 815, 106, [-35, -180, 20]),
        (1109, 815, 106, [-68, -158, 15]),
        (277, 1186, 102, [-38, -178, 15]),
        (1223, 1138, 106, [-124, 8, 30]),
        (1109, 1186, 101, [-100, -147, 10]),
    ]
    a, b, c, pos = layouts[index]
    return {5: demo.sample(a)[0][5], 103: demo.sample(b)[0][103], c: pos}, [
        (5, "盘"),
        (103, "盒"),
        (c, "持"),
    ]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--cases", nargs="+", type=int, default=[1, 2, 3, 4, 5])
    p.add_argument("--two", action="store_true")
    p.add_argument("--brain", action="store_true")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    j = Journal(a.out / "checkpoints.db")
    planner = demo.Brain() if a.brain else demo.replay
    try:
        for ii, i in enumerate(a.cases):
            scene, actions = fixture(i)
            if a.two:
                actions = actions[:2]
            modes = (
                ["independent", "chain"] if a.two else ["independent", "mixed", "chain"]
            )
            tests = [("solo" + str(t), [(t, g)]) for t, g in actions] + [
                (k, actions) for k in modes
            ]
            origin = None
            for k, seq in tests[:: 1 if ii % 2 == 0 else -1]:
                demo.guard()
                key = f"{i}-{k}"
                before = time.monotonic()
                r = run(
                    277,
                    "pair",
                    seq,
                    planner,
                    j,
                    key,
                    k if k in modes else "independent",
                    True,
                    scene,
                )
                r.update(scene=scene, mode=k, case=i, elapsed=time.monotonic() - before)
                pre = r["rows"][0]["result"]["pre_mm"]
                if origin is None:
                    origin = pre
                assert origin == pre
                passed = set()
                for row in r["rows"]:
                    deps = r["spec"][str(row["target"])].get("deps", [])
                    assert set(deps) <= passed
                    if row["ok"]:
                        passed.add(str(row["target"]))
                for t in r["blocked"]:
                    assert not set(r["spec"][str(t)]["deps"]) <= passed
                with (a.out / "records.jsonl").open("a", encoding="utf8") as f:
                    print(json.dumps(r, ensure_ascii=False), file=f)
    finally:
        if a.brain:
            planner.close()
        j.close()


if __name__ == "__main__":
    main()
