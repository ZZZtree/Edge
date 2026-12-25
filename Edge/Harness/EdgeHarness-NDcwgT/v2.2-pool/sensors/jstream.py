"""Closed loop pantry runs with the existing X/F/G inference worker."""

from pathlib import Path
import json, time, tempfile, argparse, os
from concurrent.futures import ThreadPoolExecutor
from pantry import Kitchen, Move, NAMES, ORDER, START, moves, mj, np
from pantry_view import View, scan
from perf_process import Process
from transfer import schedule
from multi_report import read, span, pct, mean

clock = time.monotonic
DEFAULT = "把台面从左到右整理成咖啡、麦片、茶叶，最右边留空。"


def interpret(text):
    from planner import Brain

    b = Brain()
    opts = ["".join(NAMES[i] for i in order) for order in ORDER]
    try:
        b.start()
        schema = dict(
            type="object",
            properties={"order": dict(type="string", enum=opts + ["拒绝"])},
            required=["order"],
            additionalProperties=False,
        )
        reply = b.request(
            "/v1/chat/completions",
            dict(
                messages=[
                    dict(
                        role="system",
                        content="你整理厨房。把指令中三件食品从画面左至右的目标次序拼接成order。仅支持咖啡、麦片、茶叶各一次，第四格留空。顺序不明或要求其他操作返回拒绝。",
                    ),
                    dict(role="user", content=text),
                ],
                temperature=0,
                max_tokens=48,
                response_format=dict(
                    type="json_schema",
                    json_schema=dict(name="pantry", strict=True, schema=schema),
                ),
            ),
        )
        out = json.loads(reply["choices"][0]["message"]["content"])["order"]
        if out not in opts:
            raise ValueError("请明确指定咖啡、麦片、茶叶从左到右的完整顺序")
        return ORDER[opts.index(out)]
    finally:
        b.stop()


def names(layout):
    return " · ".join(NAMES[i] if i is not None else "空位" for i in layout)


class Render:
    def __init__(self, proc, ring, layout):
        self.r = Kitchen(layout)
        self.cam = View(self.r)
        self.proc = proc
        self.ring = ring

    def capture(self, pos, seq=None, due=0, t=0):
        self.r.d.qpos[:] = pos
        mj.mj_forward(self.r.m, self.r.d)
        if seq is None:
            return self.cam.render()
        depth = self.proc.depth
        if seq >= depth and self.proc.acks.get(timeout=3) != seq - depth:
            raise RuntimeError("帧槽序号错误")
        image = self.cam.render(out=self.ring[2 * (seq % depth)])
        self.proc.send(f"frame {seq} {due} {t} {clock()}")
        return image.copy() if os.environ["BASE"]=="1" else None


def run_move(root, mode, idx, r, job, proc, pool, view, emit, cancel):
    trial = f"{idx}-{mode}"
    a = Move(r, job)
    src = "左" if a.src < 2 else "右"
    side = "左" if a.dst < a.src else "右"
    expected = ("A" if src == "左" else "B") + ("A" if side == "左" else "B") + "A"
    prompts = [
        f"从桌面{src}侧夹起{NAMES[a.item]}盒。",
        f"下一步向{side}侧移动。",
        "到达目标位置后放下物品并松开。",
    ]
    label = f"{NAMES[a.item]}   {a.src+1} → {a.dst+1}"
    result, frame = stream(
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
    )
    result["observed"] = scan(frame)
    return result


def stream(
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
    revise=None,
):
    idx = int(trial.split("-")[0])
    proc.send(f"begin {trial} {mode}")
    for j, prompt in enumerate(prompts):
        proc.send(f"prompt {j} {prompt}")
    steps = schedule("steady")
    choices = ""
    times = []
    poses = []
    pending = None
    import subprocess
    mode=os.environ['STREAM']
    if mode!='solo':
        side=subprocess.Popen([os.environ.get('SENSOR_EXE','sensors/joint'),mode,'12','4','60','44'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        assert side.stdout.readline().strip()=='READY'
    if os.getenv('PARTITION'):os.sched_setaffinity(0,{11})
    start=clock()+0.12
    if mode!='solo':
        side.stdin.write(str(round(start*1e9))+chr(10))
        side.stdin.flush()

    if mode != "X":
        proc.send(f"calendar {start} " + " ".join(str((s - 1) * 5) for s in steps))
    stage_times=[]
    for step in range(1, 2401):
        if cancel():
            raise InterruptedError("已停止仿真")
        due = start + (step - 1) * 0.005
        delay = due - clock()
        if delay > 0:
            time.sleep(delay)
        times.append(clock())
        
        if revise is not None and step == 700:
            update = revise()
            if update:
                expected, prompts, label = update
                proc.send(f"prompt 1 {prompts[1]}")
        if step == 17:
            proc.send("prime")
        if step in (321, 871, 1431):
            proc.send(f"ask {(321,871,1431).index(step)} {clock()}")
        if step in (461, 1076, 1661):
            op, j, c = proc.recv().split()
            if op != "choice" or int(j) != len(choices) or c != expected[len(choices)]:
                raise ValueError(f"千问在第{idx+1}步选择{c}，与计划不一致，已中止")
            choices += c
        before_tick=clock()
        a.tick()
        stage_times.append((clock()-before_tick,r.d.ncon))
        if step % 8 == 0:
            if pending:
                frame = pending.result(timeout=4)
                emit(frame, label, a.phase, choices, step)
            pose = r.d.qpos.copy()
            poses.append(pose)
            pending = pool.submit(view.capture, pose, step // 8 - 1, due, clock())
    frame = pending.result(timeout=4)
    emit(frame, label, a.phase, choices, 2400)
    proc.send("end")
    if proc.recv() != ("end 0" if mode == "X" else "end 307"):
        raise RuntimeError("后端未完成全部请求")
    for seq in range(300 - proc.depth, 300):
        if proc.acks.get(timeout=3) != seq:
            raise RuntimeError("帧槽未归还")
    np.save(root / (trial + ".npy"), poses)
    if mode!='solo':
        raw=side.communicate(timeout=5)[0]
        (root/(trial+'.load')).write_text(raw)
        if side.returncode not in (0,3):raise RuntimeError('sensor worker failed')
    result = a.result()
    np.savetxt(root / (trial+".timing"),np.array(times)-start,fmt="%.7f")
    np.savetxt(root / (trial+".ticks"),stage_times,fmt="%.8f")
    result.update(
        trial=trial,
        mode=mode,
        choices=choices,
        prompts=prompts,
        start=start,
        seconds=clock() - start,
        control_p99=pct(np.diff(times) * 1e3),
        control_max=pct(np.diff(times) * 1e3, 100),
    )
    return result, frame


def run(
    root,
    modes="G",
    text=DEFAULT,
    layout=START,
    emit=lambda *a: None,
    notify=print,
    cancel=lambda: False,
    order=None,
):
    os.environ["ACTION_HEAD"] = "1"
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    if order is None:
        notify("千问正在解析目标顺序")
        order = interpret(text)
    if cancel():
        raise InterruptedError("已停止仿真")
    target = tuple(order) + (None,)
    meta = dict(text=text, layout=layout, target=target, modes=modes)
    (root / "plan.json").write_text(json.dumps(meta, ensure_ascii=False))
    notify("目标顺序  " + names(target))
    if layout == target:
        notify("已符合目标顺序，无需移动")
        return []
    results = []
    notify("正在加载多模型推理服务")
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d, ThreadPoolExecutor(
        max_workers=1
    ) as pool:
        path = Path(d) / "frames"
        ring = np.memmap(path, mode="w+", dtype=np.uint8, shape=(64, 540, 800, 3))
        proc = Process(root, path)
        view = None
        try:
            if cancel():
                raise InterruptedError("已停止仿真")
            proc.send("map")
            tag, count = proc.recv().split()
            if tag != "mapped" or not 1 <= int(count) <= 32:
                raise RuntimeError("帧缓冲初始化失败")
            proc.depth = int(count)
            view = pool.submit(Render, proc, ring, layout).result()
            for mode in modes:
                r = Kitchen(layout)
                frame = pool.submit(view.capture, r.d.qpos.copy()).result()
                observed = scan(frame)
                emit(frame, "初始识别", names(observed), "", 0)
                idx = 0
                while observed != target:
                    if idx >= 4:
                        raise RuntimeError("未能在四步内完成")
                    job = moves(observed, order)[0]
                    notify(f"{mode}  第 {idx+1} 次搬运    " + names(observed))
                    result = run_move(
                        root, mode, idx, r, job, proc, pool, view, emit, cancel
                    )
                    check = list(observed)
                    item, src, dst = job
                    check[src], check[dst] = None, item
                    observed = result["observed"]
                    result["ok"] = result["ok"] and tuple(check) == observed
                    results.append(result)
                    (root / "moves.json").write_text(
                        json.dumps(results, ensure_ascii=False)
                    )
                    notify(
                        f'{mode}   {NAMES[item]}  {src+1} → {dst+1}    误差 {result["error_mm"]} mm   '
                        + ("通过" if result["ok"] else "失败")
                    )
                    if not result["ok"]:
                        raise RuntimeError("接触、落点、干扰物或视觉复核未通过")
                    idx += 1
                notify(f"{mode}   归位完成    " + names(observed))
        finally:
            if view:
                pool.submit(view.cam.close).result()
            if (
                not cancel()
                and len(results)
                and results[-1]["ok"]
                and len(results) == len(moves(layout, order)) * len(modes)
            ):
                proc.close()
            else:
                proc.p.terminate()
                proc.p.wait(timeout=8)
    for m in modes:
        f = [v for v in read(root, "frames") if v["trial"].endswith(m)]
        q = [v for v in read(root, "language") if v["trial"].endswith(m)]
        notify(
            f"{m}   视觉 P99 {pct(span(f,'end','due')):.1f} ms    动作等待 {mean(span(q,'first','sent')):.0f} ms"
        )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root")
    p.add_argument("modes", choices=["X", "F", "G", "XG", "GX", "XFG"])
    p.add_argument("--text", default=DEFAULT)
    args = p.parse_args()
    run(args.root, args.modes, args.text)
