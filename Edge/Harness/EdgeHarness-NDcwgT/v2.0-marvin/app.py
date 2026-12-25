from PyQt5.QtWidgets import (
    QApplication,
    QWidget,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QLineEdit,
    QSlider,
    QSizePolicy,
)
from PyQt5.QtCore import QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QPixmap, QImage
from camera import Camera
from marvin import *
from bench import Benchmark, mean
from planner import Brain, Voice
import time, threading, subprocess, os, traceback

CSS = """
QWidget{background:#edf2f6;color:#203950;font:16px 'Noto Sans CJK SC';}
QFrame#panel{background:white;border-radius:14px;}
QLabel{background:transparent;}
QLabel#heading{font-size:19px;font-weight:700;color:#122f49;}
QLabel#brand{font-size:26px;font-weight:800;color:#153959;}
QLabel#small{font-size:14px;color:#54718a;}
QLabel#status{font-weight:600;color:#057265;background:#d9f4eb;border-radius:9px;padding:8px 15px;}
QLabel#stats{font-size:16px;font-weight:600;color:#16446a;background:#e8f2fc;padding:10px;border-radius:8px;}
QLabel#screen{background:#bacde1;border-radius:8px;}
QPushButton,QLineEdit,QComboBox{border:1px solid #d2dfe8;padding:8px 12px;border-radius:8px;background:#fff;}
QPushButton:hover{background:#e8f2fc;border-color:#6a9fc4;}
QPushButton#go{background:#007767;color:white;border:0;font-weight:600;}
QPushButton#go:hover{background:#006256;}
QPushButton#test{background:#16446a;color:white;border:0;font-weight:600;}
QPushButton:disabled,QComboBox:disabled{background:#eef2f6;color:#879cad;}
QSlider{background:white;}
QSlider::groove:horizontal{height:5px;background:#d1dfe9;}
QSlider::sub-page:horizontal{background:#008876;}
QSlider::handle:horizontal{background:#008876;width:16px;margin:-6px 0;border-radius:8px;}
"""


def label(p, text, kind="", wrap=False):
    q = QLabel(text)
    q.setObjectName(kind)
    q.setWordWrap(wrap)
    p.addWidget(q)
    return q


def row(p):
    h = QHBoxLayout()
    h.setSpacing(9)
    p.addLayout(h)
    return h


def card(p, weight=0):
    box = QFrame()
    box.setObjectName("panel")
    p.addWidget(box, weight)
    v = QVBoxLayout(box)
    v.setSpacing(10)
    v.setContentsMargins(18, 15, 18, 15)
    return v


def combo(p, choices):
    c = QComboBox()
    c.addItems(choices)
    p.addWidget(c, 1)
    return c


class Lab(QWidget):
    reply = pyqtSignal(int, str, str, float)

    def __init__(self):
        super().__init__()
        self.test = "--test" in sys.argv
        self.robot = Robot()
        self.camera = Camera(self.robot)
        self.brain = None
        self.generation = 0
        self.pending = False
        self.bench = None
        self.cycle = None
        self.checkpoint = False
        self.buttons = []
        self.setWindowTitle("EdgeHarness 2.0  ·  Marvin 双臂实验台")
        self.resize(1410, 925)
        self.setStyleSheet(CSS)
        base = QVBoxLayout(self)
        base.setContentsMargins(22, 14, 22, 18)
        base.setSpacing(13)
        top = row(base)
        label(top, "EdgeHarness   /   Marvin", "brand")
        label(top, "   2.0    ·    双臂灵巧手实验台", "small")
        top.addStretch()
        label(top, "●   MuJoCo 仿真     /     真机未连接", "status")
        self.button(top, "重置场景", self.reset, lock=False)
        body = row(base)
        body.setSpacing(16)
        left = QVBoxLayout()
        body.addLayout(left, 1)
        left.setSpacing(12)
        view = card(left, 1)
        head = row(view)
        label(head, "工作台", "heading")
        self.phase = label(head, "就绪", "small")
        head.addStretch()
        self.view = combo(
            head,
            [
                "全景",
                "双手近景",
                "左腕相机",
                "右腕相机",
                "头部 RGB",
                "头部深度 · 0–2 m",
                "ZED 左",
                "ZED 右",
            ],
        )
        self.view.setMinimumWidth(210)
        self.screen = label(view, "", "screen")
        self.screen.setAlignment(Qt.AlignCenter)
        self.screen.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.screen.setMinimumSize(520, 310)
        view.setStretch(1, 1)
        self.live = label(view, "", "stats")
        self.sense = label(view, "", "small", True)
        plan = card(left)
        h = row(plan)
        label(h, "语言指令", "heading")
        h.addStretch()
        label(h, "Qwen 3.5 9B   ·   Vosk 中文", "small")
        h = row(plan)
        self.prompt = QLineEdit("双手抬起红色方块，保持后放回桌面")
        self.prompt.setMaxLength(300)
        h.addWidget(self.prompt, 1)
        self.button(h, "语音 4 秒", lambda: self.ask(True))
        self.button(h, "解析并执行", lambda: self.ask(False), "go")
        self.prompt.returnPressed.connect(lambda: self.ask(False))
        self.notice = label(
            plan, "支持双手抬放红块、左手或右手握拳、张开双手、复位。", "small", True
        )
        sidebar = QWidget()
        sidebar.setFixedWidth(414)
        body.addWidget(sidebar)
        right = QVBoxLayout(sidebar)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(12)
        action = card(right)
        label(action, "双手协作", "heading")
        label(action, "160 g 自由物块    /    接触夹持    /    保持 2 s", "small")
        self.button(action, "运行抬升与放回  ·  11 s 仿真", self.start_cycle, "go")
        self.score = label(
            action, "从初始姿态启动，完成后检查高度与落点。", "small", True
        )
        manual = card(right)
        label(manual, "关节控制    ·    56 轴", "heading")
        h = row(manual)
        self.group = combo(h, ["左臂", "右臂", "左手", "右手", "颈部"])
        self.joint = combo(h, [])
        self.joint.setMinimumWidth(212)
        self.slider = QSlider(Qt.Horizontal)
        manual.addWidget(self.slider)
        self.angle = label(manual, "", "small")
        self.group.currentIndexChanged.connect(self.group_changed)
        self.joint.currentIndexChanged.connect(self.joint_changed)
        self.slider.valueChanged.connect(self.slide)
        self.group_changed()
        h = row(manual)
        self.button(h, "左手握拳", lambda: self.hand("close_left"))
        self.button(h, "右手握拳", lambda: self.hand("close_right"))
        self.button(h, "双手张开", lambda: self.hand("open_both"))
        perf = card(right, 1)
        label(perf, "Harness 对照实验", "heading")
        label(
            perf,
            "相同轨迹和初态，依次运行两种策略。并发负载使用全景画面、录音与仿真状态。",
            "small",
            True,
        )
        self.button(perf, "开始 A / B 测试", self.compare, "test")
        self.summary = label(
            perf, "A   直接调用\nB   分块推理 + 前缀复用 + 视觉优化", "stats", True
        )
        self.resources = label(
            perf, "记录视觉延迟、首 token 延迟、CPU、GPU 和统一内存。", "small", True
        )
        perf.addStretch()
        self.reply.connect(self.accept)
        self.last = self.frame = time.monotonic()
        self.credit = 0
        self.clock = QTimer(self)
        self.clock.setTimerType(Qt.PreciseTimer)
        self.clock.timeout.connect(self.tick)
        self.draw()
        self.clock.start(5)
        if self.test:
            QTimer.singleShot(350, self.compare)

    def button(self, p, t, fn, kind="", lock=True):
        b = QPushButton(t)
        b.setObjectName(kind)
        b.clicked.connect(lambda checked=False: fn())
        p.addWidget(b)
        if lock:
            self.buttons.append(b)

    def busy(self):
        return bool(self.cycle or self.pending or self.bench)

    def lock(self):
        for x in self.buttons + [self.slider, self.prompt]:
            x.setEnabled(not self.busy())
        self.view.setEnabled(not self.bench)

    def group_changed(self):
        self.joint.clear()
        self.joint.addItems(list(self.robot.groups.values())[self.group.currentIndex()])

    def joint_changed(self):
        n = self.joint.currentText()
        if not n:
            return
        lo, hi = np.rad2deg(self.robot.bounds(n)) * 10
        self.slider.blockSignals(True)
        self.slider.setRange(math.ceil(lo), math.floor(hi))
        self.slider.setValue(
            round(np.rad2deg(self.robot.target[self.robot.ids[n]]) * 10)
        )
        self.slider.blockSignals(False)

    def slide(self, v):
        if not self.busy():
            self.robot.set_joint(self.joint.currentText(), math.radians(v / 10))

    def hand(self, op):
        verb, side = op.split("_")
        for s in "lr" if side == "both" else side[:1]:
            self.robot.grip(s, float(verb == "close"))
        self.joint_changed()

    def draw(self):
        r = self.robot
        arr = self.camera.render(self.view.currentIndex())
        img = QImage(
            arr.data, arr.shape[1], arr.shape[0], arr.strides[0], QImage.Format_RGB888
        ).copy()
        if self.bench:
            self.bench.publish(img)
        self.screen.setPixmap(
            QPixmap.fromImage(img).scaled(
                self.screen.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        f = r.forces()
        self.live.setText(
            f"物块高度差   {1000*r.height():.1f} mm       左手法向力   {f['l']:.1f} N       右手法向力   {f['r']:.1f} N"
        )
        self.sense.setText(
            f"原生触觉激活     左  {np.count_nonzero(r.tactile('l'))} / 270       右  {np.count_nonzero(r.tactile('r'))} / 270      ·      接触力来自物理求解器"
        )
        name = self.joint.currentText()
        i = r.ids[name]
        self.angle.setText(
            f"目标   {np.rad2deg(r.target[i]):.1f}°       实测   {np.rad2deg(r.d.qpos[r.qidx[i]]):.1f}°"
        )
        if self.cycle:
            self.joint_changed()
            tag = (
                ("A  直接调用" if self.bench.kind == "b" else "B  Harness")
                if self.bench
                else "动作演示"
            )
            self.phase.setText(
                f"   {tag}   /   {self.cycle.stage}    {self.cycle.i/200:.1f} s"
            )
            if self.test and not self.checkpoint and self.cycle.i >= 1100:
                self.checkpoint = True
                self.grab().save("marvin.png")

    def tick(self):
        now = time.monotonic()
        dt = now - self.last
        self.last = now
        if self.bench and self.bench.active:
            self.bench.gaps.append(dt * 1000)
        self.credit = min(0.040, self.credit + dt)
        try:
            while self.credit >= 0.005:
                self.credit -= 0.005
                if self.cycle:
                    if self.cycle.tick():
                        d = self.cycle.result()
                        self.cycle = None
                        self.score.setText(
                            ("通过" if d["success"] else "未通过")
                            + f"    峰值 {d['peak_mm']} mm\n保持最低 {d['hold_min_mm']} mm   ·   落点偏移 {d['release_offset_mm']} mm"
                        )
                        self.phase.setText("   完成")
                        self.joint_changed()
                        if self.bench:
                            self.bench.stop_trial(d)
                        self.lock()
                        break
                elif not self.bench:
                    self.robot.step(5)
            if now - self.frame >= 0.033 and (not self.bench or self.bench.active):
                self.frame = now
                self.draw()
        except Exception as e:
            traceback.print_exc()
            self.abort(str(e))

    def start_cycle(self):
        if self.bench:
            self.summary.setText(
                "A   直接调用，测试中"
                if self.bench.kind == "b"
                else "B   Harness，测试中"
            )
        self.cycle = Cycle(self.robot)
        self.lock()
        self.score.setText("正在检查双手接触、保持高度和松手落点…")
        self.last = time.monotonic()
        self.credit = 0

    def compare(self):
        if self.busy():
            return
        if self.brain:
            self.brain.stop()
            self.brain = None
        self.view.setCurrentIndex(0)
        self.score.setText("等待对照测试。")
        self.robot.reset()
        self.bench = Benchmark(self)
        self.summary.setText("正在预热 YOLOX-S、Vosk 和 Qwen…")
        self.phase.setText("   对照实验")
        self.notice.setText(
            "对照期间模型并发推理，动作由相同的仿真控制器执行。点击重置可中止。"
        )
        self.lock()

    def report(self, results):
        a, b = results["b"], results["r"]

        def report_line(k, t):
            q = mean(t["Q"]["ttft_ms"])
            return f"{k}    {t['V']['p99_ms']} ms      /      {q} ms"

        self.summary.setText(
            "视觉 P99    /    平均首 token 延迟\n"
            + report_line("A", a)
            + "\n"
            + report_line("B", b)
        )

        def usage(k, t):
            return f"{k}   CPU {t['cpu_avg_pct']}%    GPU {t['gpu_avg_pct']}%    {t['ram_peak_mb']} MB"

        self.resources.setText(
            usage("A", a) + "\n" + usage("B", b) + "\n整机均值与统一内存峰值"
        )
        self.notice.setText(
            "结果保存在 runs/" + self.bench.folder.name + "/summary.json"
        )
        self.bench.close()
        self.bench = None
        self.lock()
        self.draw()
        self.phase.setText("   对照完成")
        if self.test:
            QTimer.singleShot(60, lambda: self.grab().save("result.png"))
            QTimer.singleShot(100, self.close)

    def reset(self):
        self.generation += 1
        if self.pending and self.brain:
            self.brain.stop()
            self.brain = None
        self.pending = False
        if self.bench:
            self.bench.close()
            self.bench = None
            self.summary.setText("本轮对照已停止")
        self.robot.reset()
        self.cycle = None
        self.joint_changed()
        self.phase.setText("就绪")
        self.notice.setText("已重置场景。")
        self.score.setText("等待演示。")
        self.lock()

    def abort(self, msg):
        self.reset()
        self.notice.setText(msg[:160])
        print(msg[:240])
        if self.test:
            QTimer.singleShot(100, self.close)

    def ask(self, mic):
        if self.busy():
            return
        text = self.prompt.text().strip()
        if not mic and not text:
            return
        self.pending = True
        self.lock()
        self.notice.setText(
            "请说话，录音 4 秒后显示文字，确认后再执行。"
            if mic
            else "正在调用本地千问，首次加载需要一些时间…"
        )
        if not mic and not self.brain:
            self.brain = Brain()
        b = self.brain
        gen = self.generation

        def work():
            t = time.monotonic()
            try:
                if mic:
                    try:
                        rec = subprocess.run(
                            [
                                "parec",
                                "--raw",
                                "--rate=16000",
                                "--channels=1",
                                "--format=s16le",
                                "--latency-msec=60",
                            ],
                            stdout=subprocess.PIPE,
                            timeout=4,
                        )
                        pcm = rec.stdout
                    except subprocess.TimeoutExpired as ex:
                        pcm = ex.stdout
                    if not pcm:
                        raise RuntimeError("无音频，请检查默认麦克风")
                    result = Voice().recognize(pcm)
                    if not result:
                        raise RuntimeError("未识别到语音")
                else:
                    if not b.ready:
                        b.start()
                    result = b.plan(text)
                self.reply.emit(
                    gen, "voice" if mic else "plan", result, time.monotonic() - t
                )
            except Exception as e:
                self.reply.emit(gen, "error", str(e)[:150], 0.0)

        threading.Thread(target=work, daemon=True).start()

    def accept(self, gen, kind, value, elapsed):
        if gen != self.generation:
            return
        self.pending = False
        self.lock()
        if kind == "error":
            self.notice.setText(value)
            if self.brain and not self.brain.ready:
                self.brain.stop()
                self.brain = None
            return
        if kind == "voice":
            self.prompt.setText(value)
            self.notice.setText("请核对识别文字，再点击解析并执行。")
            return
        if value == "cycle":
            self.start_cycle()
        elif value == "reset":
            self.reset()
        else:
            self.hand(value)
        self.notice.setText(
            f"Qwen 选择 {value}    ·    请求耗时 {elapsed:.2f} s，含首次模型加载"
        )

    def closeEvent(self, e):
        self.clock.stop()
        self.reset()
        if self.brain:
            self.brain.stop()
        self.camera.close()
        e.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("MarvinLab")
    w = Lab()
    w.show()
    sys.exit(app.exec_())
