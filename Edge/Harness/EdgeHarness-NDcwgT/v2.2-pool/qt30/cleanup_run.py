"""Run physical clearance, re-scan and replan under the X/F/G scheduler."""

from cleanup_view import (
    View,
    Room,
    spec,
    plan,
    station,
    Pull,
    Carry,
    NAMES,
    SHAPES,
    np,
    mj,
)
from pantry_run import (
    Render,
    stream,
    ThreadPoolExecutor,
    Path,
    tempfile,
    os,
    json,
    clock,
    read,
    span,
    pct,
    mean,
)
from queue import Queue, Empty
import argparse, time

DEST = ["蓝盘一", "蓝盘二", "抽屉", "暂存一", "暂存二", "暂存三"]


def title(j):
    return NAMES[j] + SHAPES[j]


class Scene(Render):
    def __init__(self, proc, ring, cfg):
        self.r = Room(cfg)
        self.cam = View(self.r)
        self.proc, self.ring = proc, ring

    def look(self, qpos):
        self.r.d.qpos[:] = qpos
        mj.mj_forward(self.r.m, self.r.d)
        return self.cam.observe()


def commands(action):
    if isinstance(action, Pull):
        return (
            "BAA",
            ["夹住右侧的把手。", "下一步向左侧移动。", "到位后放下并松开。"],
            "拉开抽屉",
        )
    src = "左" if action.src < 0 else "右"
    side = "左" if action.to < action.src else "右"
    expected = ("A" if src == "左" else "B") + ("A" if side == "左" else "B") + "A"
    return (
        expected,
        [
            f"从{src}侧取物。",
            f"下一步向{side}侧移动。",
            "到达目标位置后放下物品并松开。",
        ],
        title(action.item) + " → " + DEST[action.dst],
    )


def episode(
    root, mode, cfg, initial, change, proc, pool, view, emit, notify, cancel, inbox
):
    r = Room(cfg)
    drawer = initial
    version = 0
    manual = False
    log = []
    events = []
    results = dict(
        seed=cfg["seed"], mode=mode, initial=initial, events=events, steps=log, ok=False
    )

    def save():
        results.update(target=drawer, version=version)
        (root / f"{cfg['seed']}-{mode}.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=1), encoding="utf8"
        )

    def observe():
        xy, hidden = pool.submit(view.look, r.d.qpos.copy()).result()
        if len(xy) != 3:
            raise ValueError("俯视复核未找到三件食品，未继续执行")
        return xy, hidden

    def update(idx, tick, auto=None):
        nonlocal drawer, version, manual
        value = None if manual else auto
        if inbox is not None:
            while True:
                try:
                    value = inbox.get_nowait()
                    manual = True
                except Empty:
                    break
        if value is None or value == drawer:
            return False
        old = drawer
        drawer = value
        version += 1
        events.append(
            dict(stage=idx, tick=tick, previous=old, target=value, version=version)
        )
        notify(f"改令 v{version}   {NAMES[drawer]}进抽屉，旧计划作废")
        return True

    xy, hidden = observe()
    results.update(first=xy, hidden=hidden)
    notify(
        f"{mode}   布局 {cfg['seed']}   遮挡复查 "
        + ("、".join(NAMES[i] for i in hidden) or "无遮挡")
    )
    save()
    for idx in range(9):
        update(idx, 0)
        todo = plan(xy, drawer)
        if idx and not todo:
            results["ok"] = abs(r.opening - 0.49) < 0.017
            save()
            notify("收纳完成    " + NAMES[drawer] + "进抽屉，其余放入蓝盘")
            return results
        if idx == 0:
            a = Pull(r)
        else:
            i, dst = todo[0]
            a = Carry(r, i, xy[i][1], dst)
        trial = f"{cfg['seed']*10+idx}-{mode}"
        expected, prompts, label = commands(a)
        notify(f"{mode}   {idx+1}   " + label)

        def revise():
            t = clock()
            if not update(idx, 700, change if idx == 1 else None):
                return
            revised = plan(xy, drawer)
            events[-1].update(discarded=todo, new=revised, redirect=False)
            if idx and revised and revised[0][0] == a.item and revised[0][1] != a.dst:
                a.redirect(revised[0][1])
                events[-1]["redirect"] = True
                notify("当前物品改送至" + DEST[a.dst])
            events[-1]["plan_ms"] = round((clock() - t) * 1000, 3)
            return commands(a)

        clutter = np.array([r.d.body(n).xpos.copy() for n in r.clutter])
        result, _ = stream(
            root,
            trial,
            mode,
            r,
            a,
            proc,
            pool,
            view,
            emit,
            cancel,
            label,
            expected,
            prompts,
            revise,
        )
        log.append(result)
        result.update(
            old_plan=todo,
            version=version,
            clutter_mm=round(
                float(
                    np.linalg.norm(
                        clutter - [r.d.body(n).xpos for n in r.clutter], axis=1
                    ).max()
                    * 1000
                ),
                3,
            ),
        )
        result["ok"] &= result["clutter_mm"] < 8 and abs(r.opening - 0.49) < 0.017
        save()
        try:
            xy, hidden = observe()
            result.update(observed=xy, hidden=hidden)
            if idx:
                result["ok"] &= station(xy[a.item][1]) == a.dst
        except ValueError as exc:
            result.update(ok=False, reason=str(exc))
        save()
        if not result["ok"]:
            notify(
                "未通过验收，已停止本组   "
                + str(result.get("reason", result.get("err", "开度")))
            )
            return results
        notify(
            f"开度 {result['opening']} mm"
            if idx == 0
            else f"落点偏差 {result['err']} mm"
        )
    raise RuntimeError("重规划次数达到上限")


def run(
    root,
    seeds,
    modes,
    initial=1,
    change=2,
    emit=lambda *a: None,
    notify=print,
    cancel=lambda: False,
    inbox=None,
    uniform=False,
):
    root = Path(root)
    root.mkdir(parents=True)
    os.environ["ACTION_HEAD"] = "1"
    if inbox is not None and len(modes) > 1:
        raise ValueError("交互改令仅用于单模式")
    records = []
    cfgs = [dict(spec(s), uniform=uniform) for s in seeds]
    (root / "config.json").write_text(
        json.dumps(dict(scenes=cfgs, initial=initial, change=change, modes=modes))
    )
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d, ThreadPoolExecutor(
        max_workers=1
    ) as pool:
        path = Path(d) / "frames"
        ring = np.memmap(path, mode="w+", dtype=np.uint8, shape=(64, 540, 800, 3))
        notify("正在加载千问、视觉与语音模型")
        from multi import Process
        proc = Process(root, path)
        success = False
        try:
            proc.send("map")
            tag, count = proc.recv().split()
            if tag != "mapped" or int(count) != 8:
                raise RuntimeError("帧槽未就绪")
            proc.depth = int(count)
            for n, cfg in enumerate(cfgs):
                view = pool.submit(Scene, proc, ring, cfg).result()
                try:
                    for mode in modes[::-1] if n % 2 else modes:
                        if cancel():
                            raise InterruptedError("已停止")
                        records.append(
                            episode(
                                root,
                                mode,
                                cfg,
                                initial,
                                change,
                                proc,
                                pool,
                                view,
                                emit,
                                notify,
                                cancel,
                                inbox,
                            )
                        )
                finally:
                    pool.submit(view.cam.close).result()
            success = True
        finally:
            if success:
                proc.close()
            else:
                proc.p.terminate()
                proc.p.wait(timeout=10)
    for m in modes:
        f = [v for v in read(root, "frames") if v["trial"].endswith(m)]
        q = [v for v in read(root, "language") if v["trial"].endswith(m)]
        notify(
            f"{m}    视觉 P99 {pct(span(f,'end','due')):.1f} ms   首动作 {mean(span(q,'first','sent')):.1f} ms"
        )
    return records


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root")
    p.add_argument("modes", choices=["X", "G", "F", "XG", "GX", "XFG"])
    p.add_argument("seeds", nargs="+", type=int)
    p.add_argument("--initial", type=int, choices=range(3), default=1)
    p.add_argument("--change", type=int, choices=[-1, 0, 1, 2], default=2)
    p.add_argument("--uniform", action="store_true")
    args = p.parse_args()
    if len(set(args.seeds)) != len(args.seeds) or min(args.seeds) < 0:
        p.error("distinct nonnegative seeds")
    run(
        args.root,
        args.seeds,
        args.modes,
        args.initial,
        None if args.change < 0 else args.change,
        uniform=args.uniform,
    )
