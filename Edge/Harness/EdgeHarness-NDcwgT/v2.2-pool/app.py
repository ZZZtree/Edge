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
from adaptive import TableRobot, Lift, CASES, NAMES
import json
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
        self.stress = "--stress" in sys.argv
        self.readers = (
            int(os.environ.get("EDGE_READERS", "3")) if "--bandwidth" in sys.argv else 0
        )
        self.suite = "--suite" in sys.argv
        self.test = "--test" in sys.argv or self.suite
        self.plan = dict(action="cycle", height_mm=70, hold_ms=2000)
        self.completed = False
        self.compare_all = True
        self.robot = TableRobot()
        self.camera = Camera(self.robot)
        self.brain = None
        self.generation = 0
        self.pending = False
        self.bench = None
        self.cycle = None
        self.checkpoint = False
        self.buttons = []
        panel = "双臂搬运压力测试" if self.stress else "资源池实验台"
        self.names = (
            {"b": "直调", **NAMES, "e": "D  四线程池"} if self.stress else NAMES
        )
        if self.readers:
            panel = f"共享帧读取对照 · {self.readers} 路"
            self.names = {"e": "D  独立推理", "m": "E  共享推理"}
        self.setWindowTitle("EdgeHarness 2.2  ·  Marvin " + panel)
        self.resize(1450, 985)
        self.setStyleSheet(CSS)
        base = QVBoxLayout(self)
        base.setContentsMargins(22, 14, 22, 18)
        base.setSpacing(13)
        top = row(base)
        label(top, "EdgeHarness   /   Marvin", "brand")
        label(top, "   2.2    ·    " + panel, "small")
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
        label(h, "搬运路线" if self.stress else "语言指令", "heading")
        h.addStretch()
        label(
            h,
            (
                "固定任务    /    横向偏移相对起点"
                if self.stress
                else "Qwen 3.5 9B   ·   Vosk 中文"
            ),
            "small",
        )
        h = row(plan)
        self.prompt = QLineEdit(CASES[1][3])
        self.prompt.setMaxLength(300)
        h.addWidget(self.prompt, 1)
        if self.stress:
            from pressure import ROUTES, trial

            self.prompt.setReadOnly(True)
            self.prompt.setText(trial(1)[1])
        else:
            self.button(h, "语音 4 秒", lambda: self.ask(True))
            self.button(h, "仅执行动作", lambda: self.ask(False), "go")
            self.prompt.returnPressed.connect(lambda: self.ask(False))
        self.notice = label(
            plan,
            (
                "每轮并行 4 批物理预演，每批评估 4 种摩擦条件。"
                if self.stress
                else "抬高 40–90 mm，保持 1–3 秒后原处放回。也可控制张手、握拳和复位。"
            ),
            "small",
            True,
        )
        sidebar = QWidget()
        sidebar.setFixedWidth(414)
        body.addWidget(sidebar)
        right = QVBoxLayout(sidebar)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(12)
        action = card(right)
        label(action, "双手协作", "heading")
        self.scene = combo(action, [x[0] for x in (ROUTES if self.stress else CASES)])
        self.scene.setCurrentIndex(1)
        self.scene.currentIndexChanged.connect(self.select_scene)
        self.robot.scene_id = 1
        self.robot.reset()
        if not self.stress:
            self.button(action, "使用本场景示例指令", self.example, "go")
        self.score = label(
            action, "全景定位  /  在线逆解  /  视觉防滑修正", "small", True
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
            (
                "固定相同路线和扰动，记录模型时延、物理预演与控制间隔。"
                if self.stress
                else "复用千问生成的目标，三组使用相同初态。每轮都读取实时画面修正夹持高度。"
            ),
            "small",
            True,
        )
        actions = row(perf)
        self.button(
            actions,
            (
                "运行 E 版"
                if self.readers
                else "运行四线程版" if self.stress else "运行优化版"
            ),
            lambda: self.compare(False),
            "go",
        )
        self.button(
            actions,
            (
                "对照 D / E"
                if self.readers
                else "五组对照" if self.stress else "对照 A / B / C"
            ),
            self.compare,
            "test",
        )
        self.summary = label(
            perf,
            (
                "D 独立推理 / E 直写共享帧与同帧复用"
                if self.readers
                else (
                    "直调 / A 旧版 / B 初版 / C 优化 / D 四线程"
                    if self.stress
                    else "A   原 Harness 2.1\nB   资源池 v1\nC   共享帧池 + 自适应分块"
                )
            ),
            "stats",
            True,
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
            QTimer.singleShot(
                350, lambda: self.compare(not (self.stress and "--single" in sys.argv))
            )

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
        self.view.setEnabled(not self.bench and not self.cycle)
        self.scene.setEnabled(not self.busy())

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
        stamp = time.monotonic_ns()
        direct = False
        arr = None
        if self.bench and self.bench.kind == "m" and self.view.currentIndex() == 0:
            arr = self.bench.rgb.render(self.bench.seq + 1, self.camera, stamp)
            direct = arr is not None
        if arr is None:
            arr = self.camera.render(self.view.currentIndex())
        img = QImage(
            arr.data, arr.shape[1], arr.shape[0], arr.strides[0], QImage.Format_RGB888
        )
        if not direct:
            img = img.copy()
        if self.cycle:
            self.cycle.feedback(arr)
        if self.bench:
            self.bench.publish(img, arr, stamp, direct)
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
            tag = self.names[self.bench.kind] if self.bench else "动作演示"
            self.phase.setText(
                f"   {tag}   /   {self.cycle.stage}    {self.cycle.i/200:.1f} s"
            )
            self.score.setText(
                f"目标 {self.plan['height_mm']} mm   ·   保持 {self.plan['hold_ms']/1000:g} s   ·   μ {r.m.geom('block').friction[0]:.2f}\n视觉定位 y {self.cycle.shift*1000:+.1f} mm    抬升修正 {self.cycle.trim:.1f} mm"
            )
            if (
                self.test
                and (not self.stress or "--capture-motion" in sys.argv)
                and not self.checkpoint
                and self.cycle.i >= 1250
                and self.robot.scene_id == 1
            ):
                self.checkpoint = True
                self.grab().save(
                    str(self.bench.folder / "motion.png")
                    if self.stress
                    else "marvin.png"
                )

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
                    if self.bench and self.bench.active:
                        stamp = time.monotonic()
                        self.bench.control.append(1000 * (stamp - self.bench.last_step))
                        self.bench.last_step = stamp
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

    def select_scene(self, index):
        if self.busy():
            return
        self.robot.scene_id = index
        self.reset()
        self.example()

    def example(self):
        if self.stress:
            from pressure import trial

            self.prompt.setText(trial(self.scene.currentIndex())[1])
            return
        self.prompt.setText(CASES[self.scene.currentIndex()][3])
        self.notice.setText("可以修改高度和保持时长，再点解析并执行。")

    def start_cycle(self, prepared=None):
        self.view.setCurrentIndex(0)
        try:
            self.cycle = prepared or Lift(self.robot, self.camera, self.plan)
        except Exception as e:
            self.abort(str(e))
            return
        if self.bench:
            self.summary.setText(
                f"{self.bench.index+1} / {len(self.bench.trials)}     {self.names[self.bench.kind]}  ·  测试中"
            )
        self.lock()
        self.last = time.monotonic()
        self.credit = 0

    def compare(self, all_modes=True):
        if self.busy():
            return
        self.compare_all = all_modes
        if self.stress:
            from pressure import trial

            self.launch(
                [trial(i) for i in (range(3) if self.suite else [self.robot.scene_id])]
            )
        else:
            self.ask(False, True)

    def launch(self, plans):
        if self.brain:
            self.brain.stop()
            self.brain = None
        self.plans = plans
        self.view.setCurrentIndex(0)
        self.robot.reset()
        self.bench = Benchmark(self)
        self.summary.setText("正在预热 YOLOX-S、Vosk 和 Qwen…")
        self.phase.setText("   对照实验")
        self.notice.setText(
            "三组执行相同目标，监测推理与控制间隔。重置场景可停止测试。"
            if self.compare_all
            else "优化版运行中，实时采集资源使用与调度数据。"
        )
        if self.stress:
            self.notice.setText(
                "同一任务与扰动，三模型并行推理，每轮加 16 条物理预演。重置可停止。"
            )
        self.lock()

    def show_result(self, results):
        lines = ["策略      视觉 P99    /    控制间隔 P99"]
        for k in self.names:
            rows = [v for v in results.values() if v["mode"] == k]
            if rows:
                v = rows[-1]
                lines.append(
                    f"{'直调' if k=='b' else self.names[k][0]}          {v['V']['p99_ms']} ms    /    {v['ctrl_gap_p99_ms']} ms"
                )
        self.summary.setText("\n".join(lines))
        good = sum(d["success"] for d in results.values())
        latest = list(results.values())[-1]
        p = latest["pool"]
        self.resources.setText(
            f"通过 {good}/{len(results)}   ·   最近一轮归还 {p.get('returned',0)}/{p.get('leases',0)} 份资源\nCPU 工作线程峰值 {p.get('workers_peak',0)}    GPU 并发峰值 {p.get('gpu_peak',0)}"
            if p.get("leases")
            else f"通过 {good}/{len(results)}   ·   最近一轮未启用资源池"
        )

    def report(self, results):
        self.show_result(results)
        self.notice.setText("已保存 runs/" + self.bench.folder.name + "/summary.json")
        folder = self.bench.folder
        self.bench.close()
        self.bench = None
        self.lock()
        self.draw()
        self.phase.setText("   对照完成" if self.compare_all else "   运行完成")
        self.completed = True
        if self.test:
            QTimer.singleShot(
                100,
                lambda: self.grab().save(
                    str(folder / "result.png") if self.stress else "result.png"
                ),
            )
            QTimer.singleShot(200, self.close)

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

    def ask(self, mic, compare=False):
        if self.stress:
            return
        if self.busy():
            return
        text = self.prompt.text().strip()
        if not mic and not text:
            return
        scene = self.robot.scene_id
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
                    inputs = (
                        list(enumerate([x[3] for x in CASES]))
                        if self.suite
                        else [(scene, text)]
                    )
                    plans = []
                    for index, instruction in inputs:
                        plan = b.plan(instruction)
                        if compare and plan["action"] != "cycle":
                            raise ValueError("对照实验需要双手抬放指令")
                        if (
                            self.suite
                            and (plan["height_mm"], plan["hold_ms"]) != CASES[index][4:]
                        ):
                            raise ValueError("指令参数解析不一致，停止测试")
                        plans.append((index, instruction, plan))
                    result = json.dumps(plans, ensure_ascii=False)
                self.reply.emit(
                    gen,
                    "voice" if mic else ("compare" if compare else "plan"),
                    result,
                    time.monotonic() - t,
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
            if self.test:
                self.abort(value)
                return
            self.notice.setText(value)
            if self.brain and not self.brain.ready:
                self.brain.stop()
                self.brain = None
            return
        if kind == "voice":
            self.prompt.setText(value)
            self.notice.setText("请核对识别文字，再点击解析并执行。")
            return
        plans = json.loads(value)
        if kind == "compare":
            self.launch(plans)
            return
        self.plan = plans[0][2]
        value = self.plan["action"]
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
    app.setApplicationName(
        "MarvinBandwidth"
        if "--bandwidth" in sys.argv
        else "MarvinStress22" if "--stress" in sys.argv else "MarvinPool22"
    )
    w = Lab()
    w.show()
    status = app.exec_()
    sys.exit(1 if w.test and not w.completed else status)
