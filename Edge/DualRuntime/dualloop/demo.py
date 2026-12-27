import sys, os, json, time, argparse
from pathlib import Path

P = Path(__file__).resolve().parent
ROOT = P.parent
sys.path[:0] = [
    str(ROOT / "brain9/desk_pose"),
    str(ROOT / "brain9/v1"),
    str(ROOT / "pose_tests"),
    str(ROOT),
]
import mujoco as mj

if not hasattr(mj.MjModel, "cam_orthographic") and hasattr(
    mj.MjModel, "cam_projection"
):
    mj.MjModel.cam_orthographic = property(lambda m: m.cam_projection)
from dualloop.engine import Engine, Order
from dualloop.table import run_one, World, sample, CAT
from dualloop.brain import Brain

actions = dict(持="抬升", 右="右移", 盘="上盘", 盒="入盒", 立="立放", 观="观察")


def order(seed, goal=None):
    items, bins, i, a = sample(seed)
    if not goal:
        goal = next(k for k, v in actions.items() if v == a)
    name, w, *_ = CAT[i]
    text = (
        "请把"
        + name
        + dict(
            持="抬升10厘米并保持",
            右="提起并右移10厘米",
            盘="放到托盘上",
            盒="放入盒子",
            立="立放到托盘上",
            观="仅观察",
        )[goal]
    )
    return Order(seed, text, w, goal)


def execute(c):
    items, bins, i, a = sample(c.order.seed)
    b = World(items, bins, i)
    try:
        b.vision = "raw"
        b.remember = True
        b.rig_policy = "original"
        guard()
        result = run_one(b, actions[c.goal], "new", c)
        result["head_forward"] = (
            (-b.d.cam_xmat[b.m.camera("view2").id].reshape(3, 3)[:, 2])
            .round(4)
            .tolist()
        )
        return result
    finally:
        b.close()


def replay(req):
    import re

    if "观察" in req["text"]:
        return "观"
    return (
        "近降"
        + ("捏" if int(re.search(r"宽(\d+)", req["text"])[1]) < 26 else "握")
        + "升"
        + next(
            g
            for k, g in [
                ("托盘上", "盘"),
                ("右移", "右"),
                ("盒子", "盒"),
                ("保持", "持"),
            ]
            if k in req["text"]
        )
    )


def guard():
    for z in [0, 8]:
        f = Path("/sys/class/thermal/thermal_zone%d/temp" % z)
        if f.exists() and int(f.read_text()) > 65000:
            raise RuntimeError("thermal limit")


def run(backend, orders, serial, tag, policy=None, telemetry=None):
    guard()
    e = Engine(backend, execute, policy=policy, telemetry=telemetry)
    try:
        futures = []
        for o in orders:
            f = e.submit(o)
            futures.append(f)
            if serial:
                f.result()
        rows = [f.result() for f in futures]
    finally:
        e.close()
    out = dict(
        seconds=round(time.monotonic() - e.start, 3),
        rows=rows,
        events=e.events,
        serial=serial,
        head=os.getenv("CROWD_HEAD", "default"),
        model=backend != replay,
    )
    (P / (tag + ".json")).write_text(
        json.dumps(out, ensure_ascii=False, default=float, indent=1), "utf8"
    )
    print(
        tag,
        out["seconds"],
        [(r["status"], r.get("result", {}).get("stage")) for r in rows],
        flush=True,
    )
    guard()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--real", action="store_true")
    a.add_argument("--pair", action="store_true")
    a.add_argument("--tag", default="sample")
    a.add_argument("seeds", nargs="+", type=int)
    args = a.parse_args()
    orders = list(map(order, args.seeds))
    guard()
    b = Brain() if args.real else replay
    try:
        if args.real:
            from dualloop.skills import registry

            print(
                "warm",
                b(registry().prompt(orders[0].text, orders[0].width)),
                flush=True,
            )
        if args.pair:
            run(b, orders, True, args.tag + "_serial")
        run(b, orders, False, args.tag)
    finally:
        if args.real:
            b.close()
