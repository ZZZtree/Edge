"""Single simulated right arm, fixed skills, alternating paired runs."""

import sys, json, time, hashlib
from pathlib import Path
from .paired_success import demo, fixture
from .continuous import attach, select
import raw_pose as raw
import numpy as np
from time import perf_counter as clock


def main(out, rounds):
    out.mkdir(parents=True, exist_ok=False)
    owners = []
    base = raw.segment

    def work(c):
        i = 5 if c.goal == "盘" else 103
        if not owners:
            b = demo.World(fixture(2)[0], demo.sample(277)[1], 5)
            attach(b)
            owners.append(b)
            b.capture(b.d)
        b = owners[0]
        select(b, i)
        b.commit_preview = False
        b.stream_audit = mode == "audit"
        b.audit_profile = []
        stats = dict(seg=0.0, capture=0.0, n=0)
        h = hashlib.sha256()

        def segment(*args):
            start = clock()
            m = base(*args)
            stats["seg"] += clock() - start
            stats["n"] += 1
            h.update(m)
            return m

        cap = b.capture

        def capture(*args):
            start = clock()
            frames = cap(*args)
            stats["capture"] += clock() - start
            return frames

        def record(stage, d):
            h.update(stage.encode())
            h.update(d.qpos)

        raw.segment = segment
        b.capture = capture
        try:
            start = clock()
            r = demo.run_one(b, demo.actions[c.goal], "new", c, record)
            r.update(
                stats,
                audit_profile=b.audit_profile,
                wall=clock() - start,
                digest=h.hexdigest(),
            )
            return r
        finally:
            raw.segment = base
            b.capture = cap

    e = demo.Engine(
        demo.replay, work, on_motion_close=lambda: owners and owners.pop().close()
    )
    ref = {}
    try:
        with (out / "runs.jsonl").open("x", encoding="utf8") as f:
            for rnd in range(rounds):
                for target, g in [(103, "盒"), (5, "盘")]:
                    modes = (
                        ["baseline", "fused", "tiles"]
                        if "--audit" not in sys.argv
                        else ["baseline", "audit"]
                    )
                    for mode in modes[rnd % len(modes) :] + modes[: rnd % len(modes)]:
                        demo.guard()
                        raw.IO_MODE = "baseline" if mode == "audit" else mode
                        name, w, *_ = demo.CAT[target]
                        text = (
                            "请把"
                            + name
                            + ("放到托盘上" if target == 5 else "放入盒子")
                        )
                        v = e.submit(demo.Order(277, text, w, g)).result(150)
                        if "result" not in v:
                            raise RuntimeError(v)
                        r = v["result"]
                        signature = (r["digest"], r["ok"], r["stage"], r["trace"])
                        same = ref.setdefault(target, signature) == signature
                        r.update(mode=mode, target=target, rnd=rnd, same=same)
                        print(json.dumps(r, ensure_ascii=False), file=f, flush=True)
                        print(
                            rnd,
                            target,
                            mode,
                            r["ok"],
                            same,
                            len(r["trace"]),
                            r["n"],
                            round(r["wall"], 3),
                            round(r["seg"], 3),
                            flush=True,
                        )
    finally:
        e.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]))
