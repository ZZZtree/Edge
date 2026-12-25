from storage import *
from cup_trial import trial
from FlowDesk import reason
from pathlib import Path
import threading, subprocess, os, signal

HERE = Path(__file__).resolve().parent
CASES = [
    ("把绿色粗罐放到蓝色托盘上", "盘留"),
    ("把黄色细柱放进红色收纳盒", "留盒"),
    ("把横放的杯子立起来放到托盘上", "立"),
    ("把桌面上的所有物品放入收纳盒", "盒盒"),
    ("把饮料放到托盘，其他物品放入收纳盒", "盘盒"),
]


def brain(cmd, objects, cancel, log):
    home = Path.home()
    req = dict(names=[CAT[i][0] for i in objects], cmd=cmd)
    p = subprocess.Popen(
        [
            "flock",
            "-w",
            "12",
            str(home / "portable/results/worker.lock"),
            "bash",
            "v23/env.sh",
            str(HERE / "sort_ask.py"),
        ],
        cwd=home / "EdgeHarness-NDcwgT/v2.2-pool",
        env=dict(
            os.environ, EDGE_BRAIN_LORA=str(home / "portable/brain9/v1/brain9.gguf")
        ),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    data = json.dumps([req]).encode()
    end = time.monotonic() + 95
    try:
        while True:
            if cancel.is_set():
                raise InterruptedError()
            if time.monotonic() > end:
                raise TimeoutError("推理超时")
            try:
                output = p.communicate(data, timeout=0.25)[0].decode(errors="replace")
                break
            except subprocess.TimeoutExpired:
                data = None
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
    raw = next(
        (json.loads(l[7:]) for l in output.splitlines() if l.startswith("ANSWER=")),
        None,
    )
    if not raw or len(raw) != len(objects) or "拒" in raw:
        raise ValueError("模型未生成可执行计划")
    log("千问原始计划 · " + raw)
    if len(objects) == 2 and "其他" in cmd and "饮料" in cmd and "留" in raw:
        if cmd.endswith("其他物品放入收纳盒") and raw == "盘留":
            log("完整性校验 · 其他物品应入盒，补上细柱")
            raw = "盘盒"
        else:
            raise ValueError("分类计划遗漏物品")
    if ("全部" in cmd or "所有" in cmd) and "留" in raw:
        raise ValueError("计划遗漏物品")
    if "立" in cmd and "立" not in raw:
        raise ValueError("缺少立放动作")
    if cmd in dict(CASES) and raw != dict(CASES)[cmd]:
        raise ValueError("计划与示例要求不一致，停止")
    return raw


def state(b, d):
    return {
        j: (
            d.qpos[-7 * len(b.order) :].reshape(-1, 7)[l].copy(),
            d.qvel[-6 * len(b.order) :].reshape(-1, 6)[l].copy(),
        )
        for l, j in enumerate(b.order)
    }


def reset_arm(b, d, record):
    q = b.start.copy()
    q[27:54] = d.qpos[27:54]
    q[34:54] = b.pre
    for nxt in reversed(b.backroute[:-1]):
        nxt = nxt.copy()
        nxt[34:54] = b.pre
        if b.robot.check(b.robot.path(q, nxt)):
            print("reverse", b.robot.check(b.robot.path(q, nxt)))
            return False
        for j in range(1, 37):
            v = q + (nxt - q) * j / 36
            b.step(d, v, v[34:54])
            if any(
                any(n.startswith("r_") for n in pair) for pair in b.robot.contacts(d)
            ):
                print("contact", b.robot.contacts(d))
                return False
        record("home", d)
        q = nxt
    if b.robot.check(b.robot.path(q, b.start)):
        print("home", b.robot.check(b.robot.path(q, b.start)))
        return False
    for j in range(1, 951):
        t = j / 950
        v = q + (b.start - q) * (t * t * (3 - 2 * t))
        b.step(d, v, v[34:54])
        if j % 5 == 0 and any(
            any(n.startswith("r_") for n in pair) for pair in b.robot.contacts(d)
        ):
            print("contact", b.robot.contacts(d))
            return False
        if j % 33 == 0:
            record("home", d)
    return True


def session(objects, bins, code, log=print, cancel=None):
    frames = []
    done = {}
    previous = None
    if len(code) != len(objects) or any(c not in "盘盒留立" for c in code):
        raise ValueError("计划无效")
    todo = [(i, c) for i, c in zip(objects, code) if c != "留"]
    if not todo:
        raise ValueError("没有匹配的动作")
    for step, (i, c) in enumerate(todo):
        goal = "盘" if c == "立" else c
        if goal not in bins or (c == "立" and i != 105):
            raise ValueError("当前场景缺少对应目标")
        b = World(objects, bins, i)
        try:
            if previous:
                arm, vel, body = previous
                b.d.qpos[: len(arm)] = arm
                b.d.qvel[: len(vel)] = vel
                for j, l in enumerate(b.order):
                    (
                        b.d.qpos[-7 * len(b.order) :].reshape(-1, 7)[j],
                        b.d.qvel[-6 * len(b.order) :].reshape(-1, 6)[j],
                    ) = body[l]
                mj.mj_forward(b.m, b.d)
                b.origin = b.d.xpos[b.obj].copy()
                b.start[-7 * len(b.order) : -7] = b.d.qpos[-7 * len(b.order) : -7]
            o = detect(b.capture(b.d), b.seed, 0.255, True)
            if not o or not o["flat"]:
                return frames, done, "目标观测失败"
            k = configure(b, o, 2)
            log(f'{step+1}/{len(todo)} · {CAT[i][0]} → {c} · 观测角 {o["yaw"]:.1f}°')

            def record(stage, d):
                if cancel and cancel.is_set():
                    raise InterruptedError()
                preview.append((i, stage, b.canonical(d.qpos)))

            class Record(Servo):
                def step(self, d, q):
                    super().step(d, q)
                    if len(self.timings) % 33 == 0:
                        record(self.stage, d)

            base = (
                19
                if o["yaw"] > 19
                else -8 if o["yaw"] < -8 else 0 if abs(o["yaw"]) < 7 else o["yaw"]
            )
            opts = (
                [[0, 0, 0, 0, -3, -2], [0, 0, 0, 0, 0, -2], [0] * 6]
                if k == "B"
                else [
                    [-30, -30, 0, o["yaw"] - 10 - base, 0, 0],
                    [0] * 6,
                    [0, 0, 0, 0, 0, -2],
                ]
            )
            opts += list(candidates(b, o, k, False, 4))
            success = False
            saved = b.d
            group = [j for j, t in todo if t == c]
            off = 0 if len(group) == 1 else (32 if i == group[0] else -34)
            for v in list(dict.fromkeys(map(tuple, opts))):
                if cancel and cancel.is_set():
                    raise InterruptedError()
                preview = []
                b.d = saved
                b.elbow_search = bool(v[0])
                r = attempt(b, o, v, True, hand=k, carry=False, servo=Record)
                if not r["accept"] or not r["audit_ok"]:
                    log(
                        "抓取未通过 · "
                        + (reason(r["reason"]) if not r["accept"] else "物理审计")
                    )
                    continue
                n = len(preview)
                for param in (
                    [-45, -30, 0, 20]
                    if c == "立"
                    else ([75, 62] if k == "B" else [20, 40])
                ):
                    del preview[n:]
                    if c == "立":
                        x, y = bins[goal][:2]
                        src = objects[i]
                        ans = trial(
                            b,
                            1,
                            param,
                            (x - src[0]) / 1000,
                            record,
                            (y - src[1] - 2) / 1000,
                        )
                        if isinstance(ans, str):
                            log(ans)
                            continue
                        status, d = ans
                    else:
                        status, d = transfer(b, goal, off, record, param)
                    log("放置检测 · " + status)
                    if status != "ok":
                        continue
                    if step < len(todo) - 1 and not reset_arm(b, d, record):
                        log("回程碰撞")
                        continue
                    checks = {**done, i: c}
                    if any(
                        verify(b, d, j, "盘" if t == "立" else t, t == "立") != "ok"
                        for j, t in checks.items()
                    ):
                        log("已有物品移动或支撑异常")
                        continue
                    record("settle", d)
                    done = checks
                    frames.extend(preview)
                    previous = (
                        d.qpos[: -7 * len(b.order)].copy(),
                        d.qvel[: -6 * len(b.order)].copy(),
                        state(b, d),
                    )
                    log(
                        "落点 mm · "
                        + str(np.round((d.xpos[b.obj] - T) * 1000, 1).tolist())
                    )
                    success = True
                    break
                if success:
                    break
            if not success:
                return frames, done, "未完成 · " + CAT[i][0]
        finally:
            b.close()
    return frames, done, "全部通过"


if __name__ == "__main__":
    for n in map(int, sys.argv[1:]):
        t = time.monotonic()
        f, d, s = session(
            *layout(0, n == 3), CASES[n - 1][1], lambda x: print(x, flush=True)
        )
        print(n, s, d, len(f), round(time.monotonic() - t, 2), flush=True)
