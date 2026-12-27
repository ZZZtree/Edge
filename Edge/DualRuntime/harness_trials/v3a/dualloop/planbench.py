from .tierplan import PlanRoute
from .tiers import Epoch, clock
from .brain import Brain
from .skills import registry
import csv, sys


def main(out):
    cases = [
        ("请把黄色细柱抬升10厘米并保持", 18, "持"),
        ("把蓝色方盒提起并右移10厘米", 38, "右"),
        ("拿起绿色饮料罐放到托盘上", 55, "盘"),
        ("将黄色细柱收纳进盒子", 17, "盒"),
        ("抓起蓝色方盒保持不动", 38, "持"),
        ("把绿色饮料罐提起并右移10厘米", 55, "右"),
    ]
    brain = Brain()
    try:
        r = PlanRoute(brain, registry(), "brain9-v1")
        brain(r.reg.prompt("请观察", 20))
        with open(out, "x", newline="") as f:
            w = csv.writer(f)
            w.writerow(["rep", "case", "mode", "route", "code", "goal", "ok", "ms"])
            for i in range(6):
                modes = ["model", "rules", "reuse"]
                modes = modes[i % 3 :] + modes[: i % 3]
                if i >= 3:
                    modes.reverse()
                for mode in modes:
                    for j, (text, width, goal) in enumerate(cases):
                        ctx = Epoch(
                            "desk",
                            "live",
                            str(j),
                            int(i >= 4),
                            1,
                            (("target", int(i >= 4)),),
                        )

                        def check():
                            if clock() - t > 15000000000:
                                raise TimeoutError

                        t = clock()
                        route, code, k = r.propose(ctx, text, width, check, mode)
                        ok = True
                        try:
                            r.confirm(k, code, goal, check)
                        except ValueError:
                            ok = False
                        w.writerow(
                            [
                                i,
                                j,
                                mode,
                                route,
                                code,
                                goal,
                                int(ok),
                                (clock() - t) / 1e6,
                            ]
                        )
                    f.flush()
    finally:
        brain.close()


if __name__ == "__main__":
    main(sys.argv[1])
