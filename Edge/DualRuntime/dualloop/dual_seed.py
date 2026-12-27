"""Compile simulation skills from the existing visual single-arm planner."""

import numpy as np
from .paired_success import demo, fixture
from .continuous import attach, select
from pathlib import Path
import sys


def compile_skill(i, case, out):
    def execute(c):
        b = demo.World(fixture(case)[0], demo.sample(277)[1], 5)
        try:
            attach(b)
            select(b, i)
            start = b.d.qpos.copy()
            step = b.step
            seq = []

            def trace(d, q, f):
                seq.append((q[27:54].copy(), f.copy(), c.e.state.phase))
                step(d, q, f)

            def record(stage, d):
                if stage == "reset":
                    seq.clear()

            b.step = trace
            r = demo.run_one(b, "抬升", "new", c, record)
            print(
                i, r["ok"], len(seq), r.get("delta"), [x["reason"] for x in r["trace"]]
            )
            if r["ok"]:
                phases = np.array([a[2] for a in seq])
                print(
                    [(t, int(np.where(phases == t)[0][0])) for t in set(phases)],
                    start[27:34],
                )
                print(b.d.xpos[b.obj], b.origin)
                adr = b.m.jnt_qposadr[b.m.body_jntadr[b.obj]]
                np.savez_compressed(
                    out,
                    cmd=np.array([np.r_[q[:7], f] for q, f, _ in seq]),
                    home=start[27:54],
                    pose=start[adr : adr + 7],
                    stages=phases,
                    target=i,
                    case=case,
                )
            return r
        finally:
            b.close()

    e = demo.Engine(demo.replay, execute)
    try:
        name, w, *_ = demo.CAT[i]
        v = e.submit(
            demo.Order(277, "请把" + name + "抬升10厘米并保持", w, "持")
        ).result(150)
        if "result" not in v:
            raise RuntimeError(v)
    finally:
        e.close()


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for i in (103, 5):
        compile_skill(i, 2, out / f"{i}.npz")
