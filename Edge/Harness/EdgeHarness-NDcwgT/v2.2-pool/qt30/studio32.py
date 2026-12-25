"""EdgeHarness 3.2. Run through v23/env.sh from the Orin project."""

import sys, os, time, json, random, subprocess, queue, tempfile, re, urllib.request
from pathlib import Path
from PyQt5.QtCore import QThread, pyqtSignal, QTimer, QProcess, Qt
from PyQt5.QtGui import QPixmap, QImage
from PyQt5.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QPushButton,
    QLineEdit,
    QPlainTextEdit,
    QStackedWidget,
)
from pantry_ui import Window, Job

sys.path.insert(0, "mini/general")
import agent, optimized
from state31 import snapshot, target, satisfied, guard
from skills import Robot, names, mj, np
from PIL import Image


def describe(s):
    d = s.status()
    return (
        f"位置 {s.col or '—'}　"
        + ("低位" if s.low else "高位")
        + "　"
        + ("已合拢" if s.pose else "张开")
        + "　接触 "
        + str(d["contacts"])
    )


class Engine(QThread):
    frame = pyqtSignal(object, str)
    log = pyqtSignal(str)
    metrics = pyqtSignal(str)
    decision = pyqtSignal(str)
    finished_task = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.tasks = queue.Queue()
        from collections import deque

        self.latest = deque(maxlen=1)
        self.child = None
        self.s = None
        self.pause = False
        self.layout0 = (None, 2, 1, 0)
        self.tmp = tempfile.TemporaryDirectory(dir="/dev/shm")
        self.root = Path(self.tmp.name)

    def stop_server(self):
        if self.child:
            self.child.terminate()
            try:
                self.child.wait(8)
            except subprocess.TimeoutExpired:
                self.child.kill()
                self.child.wait()
            self.child = None

    def server(self):
        for i in range(360):
            if self.isInterruptionRequested():
                raise InterruptedError()
            try:
                with urllib.request.urlopen(
                    "http://127.0.0.1:18754/health", timeout=0.5
                ) as f:
                    if f.status == 200:
                        return
            except urllib.error.HTTPError:
                pass
            except OSError:
                if self.child is None:
                    if not Path("/dev/shm/ehmini/mm.gguf").exists():
                        raise RuntimeError("缺少 mm.gguf 视觉投影文件")
                    self.log.emit("启动千问视觉服务，正在预热")
                    self.child = subprocess.Popen(
                        ["bash", "mini/general/start.sh"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.STDOUT,
                    )
            if self.child and self.child.poll() != None:
                self.child = None
                raise RuntimeError("千问启动失败")
            time.sleep(0.25)
        raise TimeoutError("模型加载超时")

    def reset(self, layout):
        if self.s:
            self.s.cam.close()
        self.layout0 = tuple(layout)
        self.s = s = Robot(tuple(layout))
        drive = s.r.drive
        self.count = 0

        def live():
            drive()
            self.count += 1
            if self.count % 12 == 0:
                self.paint()

        s.r.drive = live
        self.history = []
        self.draft = None
        self.failed = False
        self.paint()
        self.log.emit(
            "从左到右   "
            + " · ".join("空" if n is None else ["红", "蓝", "绿"][n] for n in layout)
        )

    def paint(self):
        mj.mj_forward(self.s.r.m, self.s.r.d)
        self.latest.append((self.s.cam.render().copy(), describe(self.s)))

    def ask(self, tag):
        s = self.s
        mod = optimized if self.fast else agent
        mod.s = s
        mod.root = self.root
        mod.goal = self.goal
        mod.assist = True
        img = self.root / "view.jpg"
        s.frame(img)
        mod.mapping = self.mapping
        self.decision.emit(
            "千问正在" + ("生成计划" if tag == "plan" else "复核当前画面")
        )
        import fcntl

        with open("/dev/shm/ehmini/studio31.infer.lock", "a") as lease:
            while True:
                try:
                    fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if self.pause or self.isInterruptionRequested():
                        raise InterruptedError("推理排队已取消")
                    time.sleep(0.04)
            ans = mod.ask(tag, img, self.draft, self.history)
        raw = json.loads((self.root / (tag + ".json")).read_text())["response"]
        t = raw.get("timings", {})
        self.metrics.emit(
            f"{tag}   Prefill {t.get('prompt_ms','—')} ms   Decode {t.get('predicted_ms','—')} ms   Token {t.get('prompt_n','—')} → {t.get('predicted_n','—')}"
        )
        self.tokens += t.get("predicted_n", 0)
        self.elapsed += t.get("prompt_ms", 0) + t.get("predicted_ms", 0)
        return ans

    def snapshot(self):
        state = snapshot(self.s)
        self.mapping = [[names[i] for i in col] for col in state[0]]
        return state

    def complete(self, state):
        if not satisfied(self.predicate, state):
            return False
        obs = self.s.observe_end()
        self.paint()
        if (
            not obs["free"]
            or obs["drift_mm"] > 3
            or not satisfied(self.predicate, self.snapshot())
        ):
            raise ValueError("松手后物体不稳定，停止执行")
        self.done = True
        self.decision.emit("目标已满足 · 已停止调度")
        self.log.emit("物理验收通过，取消后续动作   " + str(obs["layout"]))
        return True

    def auto(self, kind, goal, fast):
        if not goal:
            raise ValueError("请输入目标")
        if self.s.low:
            raise ValueError("当前为低位，请手动抬升后继续")
        state = self.snapshot()
        fresh = self.draft is None or (goal, fast) != (self.goal, self.fast)
        if fresh:
            self.goal, self.fast = goal, fast
            self.history = []
            self.draft = None
            self.done = False
            self.seen = set()
            self.cached = None
            self.tokens = self.elapsed = 0
            self.predicate = target(goal, state)
            self.log.emit(
                "当前任务   "
                + goal
                + "   持物 "
                + str(state[1])
                + "   "
                + str(self.mapping)
            )
            if not self.predicate:
                self.log.emit("无独立验收规则，模型完成时需人工复核")
            if self.complete(state):
                self.draft = []
                return
            self.server()
            if self.pause:
                return
            draft = self.ask("plan")["plan"]
            if self.pause or state != self.snapshot():
                self.log.emit("旧规划已失效")
                return
            self.draft = draft
            self.log.emit("计划   " + " → ".join(draft))
            self.decision.emit("计划首步   " + draft[0])
        elif self.done and self.complete(state):
            return
        if kind == "plan":
            return
        while (
            len(self.history) < 10
            and not self.pause
            and not self.isInterruptionRequested()
        ):
            state = self.snapshot()
            if self.complete(state):
                return
            if state in self.seen:
                raise ValueError("动作后重复进入相同布局和持物状态，已阻止循环")
            key = (state, self.s.col, self.s.low, self.s.r.d.qpos.tobytes())
            if self.cached and self.cached[0] == key:
                a = self.cached[1]
                self.log.emit("沿用暂停时的判决，场景未变")
            else:
                a = self.ask("judge")
                if state != self.snapshot() or key[-1] != self.s.r.d.qpos.tobytes():
                    raise ValueError("推理期间状态变化，已丢弃结果")
                self.cached = (key, a)
            if self.pause or self.isInterruptionRequested():
                return
            op = a["next"]
            line = f"持物 {a['holding']}   达标 {a['satisfied']}   下一步 {op}"
            self.log.emit(line)
            self.decision.emit(line)
            if op in ("done", "stop") or a["satisfied"]:
                self.decision.emit("已停止 · 验收未确认")
                self.log.emit("未通过独立验收，保持现场，请复核或换令")
                return
            actual = "empty" if state[1] is None else names[state[1]]
            guard(state, op)
            if self.predicate and self.predicate[0] == "on":
                _, item, base = self.predicate
                tops = [c[-1] if c else None for c in state[0]]
                dest = int(op[-1]) - 1
                if base in tops and item == state[1] and tops[dest] != base:
                    raise ValueError("落点与当前堆叠目标不符")
                if (
                    item in tops
                    and base in tops
                    and state[1] is None
                    and tops[dest] != item
                ):
                    raise ValueError("候选抓取与目标不符")
            if a["holding"] != actual:
                self.log.emit(
                    "持物判断冲突，双侧接触与控制器一致，按实测持物 " + actual + " 校验"
                )
                if a["holding"] != "empty" or not op.startswith("put_"):
                    raise ValueError("持物颜色冲突，拦截动作")
            if self.pause:
                return
            self.cached = None
            self.seen.add(state)
            result = (optimized if self.fast else agent).call(op)
            self.paint()
            self.history.append([op, result])
            self.log.emit(op + "   " + result)
            if result != "ok":
                raise ValueError(result)
            if self.s.held is None:
                obs = self.s.observe_end()
                self.paint()
                if not obs["free"] or obs["drift_mm"] > 3:
                    raise ValueError("释放后不稳定")
            new = self.snapshot()
            if self.complete(new):
                return
            if new in self.seen:
                raise ValueError("检测到状态循环，保持现场")
            self.decision.emit(op + " 已完成 · 待判决")
            if kind == "step":
                return
        if len(self.history) >= 10:
            raise ValueError("达到 10 步上限")

    def run(self):
        try:
            while not self.isInterruptionRequested():
                kind, arg, goal, fast = self.tasks.get()
                if kind == "exit":
                    break
                try:
                    if kind == "reset":
                        self.reset(arg)
                        self.decision.emit("等待指令")
                    elif kind == "unload":
                        self.stop_server()
                    elif kind == "manual":

                        if arg == "open" and not self.s.low:
                            raise ValueError("请先下降再释放")
                        if arg == "close" and not self.s.low:
                            raise ValueError("请先下降再夹持")
                        self.draft = None
                        result = self.s.tool(arg)
                        self.paint()
                        self.failed = result.startswith("fault")
                        self.log.emit(arg + "   " + result)
                        self.decision.emit("手动   " + arg)
                    elif kind == "pair":
                        for f in [False, True]:
                            if self.pause:
                                break
                            self.reset(self.layout0)
                            label = "加速" if f else "原始"
                            self.log.emit("同布局复测   " + label)
                            self.auto("run", goal, f)
                            self.log.emit(
                                f"{label}   推理累计 {self.elapsed:.0f} ms   输出 {self.tokens} Token"
                            )
                    else:
                        self.auto(kind, goal, fast)
                except Exception as e:
                    self.draft = None
                    self.log.emit("已停止   " + str(e))
                    self.decision.emit("已拦截 · 可换令或手动检查")
                finally:
                    self.finished_task.emit()
        finally:
            if self.s:
                self.s.cam.close()
            self.stop_server()
            self.tmp.cleanup()


class Studio(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EdgeHarness 3.2 · 具身智能实验平台")
        self.setStyleSheet(
            """
        QWidget{background:#eff3f6;color:#183348;font:15px 'Noto Sans CJK SC'}
        QLineEdit,QComboBox,QPlainTextEdit,QPushButton{background:white;border:1px solid #c9d6dc;border-radius:7px;padding:8px}
        QPushButton:hover{border-color:#007a73} QPushButton:disabled{color:#90a0ac}
        QLabel#head{font-size:22px;font-weight:bold} QLabel#metric{background:#163446;color:#a1ecda;border-radius:7px;padding:9px}
        QLabel#tag{font-weight:bold;color:#00776e} QPushButton#go{background:#00776e;color:white}
        """
        )
        main = QVBoxLayout(self)

        def row(parent):
            b = QHBoxLayout()
            parent.addLayout(b)
            return b

        def label(parent, text, key=""):
            w = QLabel(text)
            w.setObjectName(key)
            parent.addWidget(w)
            return w

        def btn(parent, text, fn):
            w = QPushButton(text)
            parent.addWidget(w)
            w.clicked.connect(lambda _: fn())
            return w

        bar = row(main)
        label(bar, "EdgeHarness 3.2", "head")
        self.scene = QComboBox()
        self.scene.addItems(
            [
                "随机堆叠 · Zero-shot 千问闭环",
                "厨房台面整理 · 原版",
                "杂乱厨房 · 抽屉分拣", "桌面清理 · 千问逐步判决",
            ]
        )
        bar.addWidget(self.scene)
        self.system = label(bar, "CPU —   GPU —   RAM —   EMC —", "metric")
        self.stack = QStackedWidget()
        main.addWidget(self.stack)
        page = QWidget()
        self.stack.addWidget(page)
        pagebox = QVBoxLayout(page)
        top = row(pagebox)
        self.runtime = QComboBox()
        self.runtime.addItems(["加速判决 · 448 × 302", "原始判决 · 完整画面"])
        top.addWidget(self.runtime)
        self.controls = [self.runtime]

        def control(parent, t, fn):
            b = btn(parent, t, fn)
            self.controls.append(b)
            return b

        control(top, "随机布局", lambda: self.reset(True))
        control(top, "同布局复位", self.reset)
        control(top, "原始 → 加速对照", lambda: self.submit("pair"))
        top.addStretch()
        label(top, "仅仿真   /   4 列工作台", "tag")
        body = row(pagebox)
        self.screen = label(body, "正在加载 Marvin …")
        self.screen.setFixedSize(800, 540)
        panel = QVBoxLayout()
        body.addLayout(panel)
        label(panel, "01    机械手与接触反馈", "tag")
        self.state = label(panel, "—")
        self.state.setWordWrap(True)
        label(panel, "02    千问 · 当前判断与下一步", "tag")
        self.judge = label(panel, "等待指令")
        self.judge.setWordWrap(True)
        label(panel, "03    最近一次推理", "tag")
        self.metrics = label(panel, "Prefill —   Decode —   Token —")
        self.metrics.setWordWrap(True)
        label(panel, "04    计划 / 结果 / 拦截原因", "tag")
        self.log = QPlainTextEdit()
        self.log.setMinimumWidth(365)
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(200)
        panel.addWidget(self.log)
        manual = row(pagebox)
        label(manual, "手动控制", "tag")
        for text, cmd in [(f"列 {i}", f"goto_{i}") for i in range(1, 5)] + [
            ("下降", "down"),
            ("夹持", "close"),
            ("抬升", "up"),
            ("释放", "open"),
        ]:
            control(manual, text, lambda c=cmd: self.submit("manual", c))
        flow = row(pagebox)
        self.prompt = QLineEdit("把绿色方块放到蓝色方块上面。")
        flow.addWidget(self.prompt, 1)
        self.controls.append(self.prompt)
        control(flow, "语音", self.voice)
        for t, k in [("发送并规划", "plan"), ("单步执行", "step"), ("连续执行", "run")]:
            b = control(flow, t, lambda cmd=k: self.submit(cmd))
        b.setObjectName("go")
        self.pause = btn(flow, "暂停", self.hold)
        self.prompt.returnPressed.connect(lambda: self.submit("plan"))
        self.engine = Engine()
        self.engine.log.connect(self.log.appendPlainText)
        self.refresh = QTimer(self)
        self.refresh.timeout.connect(self.draw_latest)
        self.refresh.start(33)
        self.engine.metrics.connect(self.metrics.setText)
        self.engine.decision.connect(self.judge.setText)
        self.engine.finished_task.connect(self.release)
        self.engine.start()
        self.pending = None
        self.busy = False
        self.closing = False
        self.rec = None
        self.pages = {0: page}
        self.scene.currentIndexChanged.connect(self.switch)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.lock_scene)
        self.timer.start(200)
        self.soc = QProcess(self)
        self.soc.readyReadStandardOutput.connect(self.sample)
        self.soc.start("/usr/bin/tegrastats", ["--interval", "600"])
        self.reset()

    def sample(self):
        while self.soc.canReadLine():
            t = bytes(self.soc.readLine()).decode(errors="replace")
            cpu = re.search(r"CPU \[(.*?)\]", t)
            if not cpu:
                continue
            u = [int(x.split("%")[0]) if "%" in x else 0 for x in cpu[1].split(",")]

            def get(key):
                m = re.search(key + r" (\d+%|\d+/\d+MB)", t)
                return m[1] if m else "不可用"

            self.system.setText(
                f"CPU {sum(u)/len(u):.0f}%    GPU {get('GR3D_FREQ')}    RAM {get('RAM')}    EMC {get('EMC_FREQ')}"
            )

    def active(self):
        w = self.stack.currentWidget()
        return getattr(w, "worker", None) or getattr(w, "job", None)

    def lock_scene(self):
        self.scene.setEnabled(not self.busy and not self.active())

    def switch(self, i):
        if self.busy or self.active():
            self.scene.blockSignals(True)
            self.scene.setCurrentIndex(
                next(
                    k for k, w in self.pages.items() if w == self.stack.currentWidget()
                )
            )
            self.scene.blockSignals(False)
            return
        if i not in self.pages:
            if i == 3:
                from panel32 import Panel
                w = Panel(self.engine)
            elif i == 1:
                w = Window()
            else:
                from cleanup_ui import Desk

                w = Desk()
            self.pages[i] = w
            self.stack.addWidget(w)
        self.stack.setCurrentWidget(self.pages[i])
        if i in (1,2):
            self.engine.stop_server()

    def draw_latest(self):
        if self.engine.latest:
            self.display(*self.engine.latest.pop())

    def display(self, image, state):
        self.screen.setPixmap(
            QPixmap.fromImage(
                QImage(image.data, 800, 540, 2400, QImage.Format_RGB888).copy()
            )
        )
        self.state.setText(state)

    def lock(self):
        self.busy = True
        self.scene.setEnabled(False)
        for b in self.controls:
            b.setEnabled(False)

    def release(self):
        self.draw_latest()
        self.busy = False
        for b in self.controls:
            b.setEnabled(True)
        self.pause.setEnabled(False)
        self.lock_scene()
        if self.closing:
            QTimer.singleShot(0, self.close)
        elif self.pending:
            k, text = self.pending
            self.prompt.setText(text)
            self.pending = None
            self.submit(k)

    def reset(self, shuffle=False):
        layout = list(self.engine.layout0)
        if shuffle:
            random.shuffle(layout)
        self.metrics.setText("Prefill —   Decode —   Token —")
        self.submit("reset", layout)

    def submit(self, k, arg=None):
        if self.busy:
            if self.engine.pause and k in ("plan", "step", "run"):
                self.pending = (k, self.prompt.text().strip())
                self.log.appendPlainText("等待动作边界，保留最新请求")
            return
        self.lock()
        self.engine.pause = False
        self.pause.setEnabled(k in ("run", "step", "pair", "plan"))
        self.engine.tasks.put(
            (k, arg, self.prompt.text().strip(), self.runtime.currentIndex() == 0)
        )

    def hold(self):
        self.engine.pause = True
        self.pending = None
        self.prompt.setEnabled(True)
        for b in self.controls:
            if isinstance(b, QPushButton) and b.text() in (
                "发送并规划",
                "单步执行",
                "连续执行",
            ):
                b.setEnabled(True)
        self.log.appendPlainText("在下一动作边界暂停，点击单步或连续执行可恢复")

    def voice(self):
        self.lock()
        self.rec = Job("", (), "", True)
        self.rec.speech.connect(self.prompt.setText)
        self.rec.log.connect(self.log.appendPlainText)
        self.rec.finished.connect(self.release)
        self.rec.start()

    def closeEvent(self, event):
        if self.active():
            self.active().requestInterruption()
            event.ignore()
            QTimer.singleShot(500, self.close)
            return
        if self.busy:
            self.closing = True
            self.engine.pause = True
            event.ignore()
            return
        if 3 in self.pages:self.pages[3].shutdown()
        self.engine.requestInterruption()
        self.engine.tasks.put(("exit", None, None, None))
        self.engine.wait()
        self.soc.terminate()
        self.soc.waitForFinished(1500)
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Studio()
    w.show()
    def initial():
        if w.busy: QTimer.singleShot(150,initial)
        else: w.scene.setCurrentIndex(3)
    QTimer.singleShot(100,initial)
    if "--test" in sys.argv:

        def check():
            if w.busy:
                QTimer.singleShot(200, check)
                return
            w.scene.setCurrentIndex(1)
            w.scene.setCurrentIndex(2)
            w.scene.setCurrentIndex(0)
            w.grab().save("/dev/shm/ehmini/ui30.png")
            print("SCENES", len(w.pages), w.system.text())
            w.close()

        QTimer.singleShot(1400, check)
    sys.exit(app.exec_())
