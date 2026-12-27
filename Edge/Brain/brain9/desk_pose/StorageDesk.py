"""Interactive Orin simulation. No device control."""

from FlowDesk import C, G, W, STYLE, btn, label, line, STAGES
from store_engine import *
import random

STAGES.update(transport="持物移动", home="回到起点", settle="检查支撑")


class Job(C.QThread):
    note = C.pyqtSignal(str)
    result = C.pyqtSignal(object)

    def run(self):
        try:
            t = time.monotonic()
            code = brain(self.cmd, self.objects, self.stop, self.note.emit)
            self.note.emit(f"计划 {code} · 推理请求 {time.monotonic()-t:.2f} s")
            frames, done, status = session(
                self.objects, self.bins, code, self.note.emit, self.stop
            )
            self.note.emit(f"已验证 {len(done)} 件 · 总耗时 {time.monotonic()-t:.2f} s")
            self.result.emit((frames, status))
        except InterruptedError:
            self.result.emit(([], "已取消"))
        except Exception as e:
            self.result.emit(([], "停止 · " + str(e)))


class Window(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BrainDesk · 桌面收纳实验")
        self.setWindowIcon(G.QIcon(str(HERE / "desk.png")))
        self.setStyleSheet(STYLE)
        self.resize(1280, 816)
        self.job = self.rr = self.b = None
        self.frames = []
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        root = W.QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        self.status = label("等待指令", "h")
        self.top = W.QCheckBox("俯视")
        self.top.toggled.connect(self.draw)
        root.addLayout(
            line(
                label("BrainDesk   /   桌面收纳", "title"),
                label("Orin  ·  Qwen3.5-9B  ·  MuJoCo", "muted"),
                None,
                btn("双臂协作", lambda: C.QProcess.startDetached("/home/rock/Edge/DualRuntime/dualloop/open_dual.sh", [])),
                self.status,
                self.top,
            )
        )
        main = W.QHBoxLayout()
        root.addLayout(main, 1)
        left = W.QVBoxLayout()
        main.addLayout(left, 1)
        self.view = W.QLabel()
        self.view.setMinimumSize(540, 390)
        self.view.setAlignment(C.Qt.AlignCenter)
        self.view.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Ignored)
        left.addWidget(self.view, 1)
        self.metric = label("", "h")
        self.play = btn("播放 / 暂停", self.toggle)
        self.replay = btn("重播", self.restart)
        left.addLayout(line(self.metric, None, self.play, self.replay))
        self.seek = W.QSlider(C.Qt.Horizontal)
        self.seek.sliderMoved.connect(self.jump)
        left.addWidget(self.seek)
        self.cmd = W.QLineEdit()
        self.cmd.returnPressed.connect(self.start)
        self.go = btn("运行指令  ↵", self.start, "go")
        self.stop = btn("停止", self.abort, "stop")
        left.addLayout(line(self.cmd, self.go, self.stop))
        left.addWidget(
            label(
                "每次从当前布局重新开始。多件任务连续执行，失败时只回放已验证的步骤。",
                "muted",
            )
        )
        panel = W.QWidget()
        panel.setFixedWidth(340)
        main.addWidget(panel)
        right = W.QVBoxLayout(panel)
        right.setSpacing(9)
        right.addWidget(label("场景与示例指令", "h"))
        self.inputs = [self.cmd, self.go]
        for j, title in enumerate(
            [
                "饮料罐放上托盘",
                "黄色细柱放入收纳盒",
                "横放杯子立放到托盘",
                "两件物品收入同一盒",
                "饮料上盘，其余入盒",
            ]
        ):
            button = btn(f"0{j+1}    {title}", lambda _, n=j: self.choose(n))
            self.inputs.append(button)
            right.addWidget(button)
        self.seed = W.QSpinBox()
        self.seed.setRange(0, 99999)
        self.seed.setPrefix("种子  ")
        self.seed.valueChanged.connect(self.reset)
        rnd = btn("随机布局", lambda: self.seed.setValue(random.randint(1, 99999)))
        default = btn("复原", lambda: self.seed.setValue(0))
        self.inputs.extend([self.seed, rnd, default])
        right.addLayout(line(self.seed, rnd, default))
        self.info = label("", "muted")
        self.info.setWordWrap(True)
        right.addWidget(self.info)
        right.addWidget(label("规划与放置检查", "h"))
        self.logs = W.QTextEdit()
        self.logs.setReadOnly(True)
        right.addWidget(self.logs, 1)
        self.choose(0)

    def choose(self, n):
        if self.job:
            return
        self.n = n
        self.cmd.setText(CASES[n][0])
        self.reset()

    def reset(self):
        if self.job:
            return
        self.abort()
        self.frames = []
        self.seek.setRange(0, 0)
        if self.rr:
            self.rr.close()
            self.b.close()
        self.objects, self.bins = layout(self.seed.value(), self.n == 2)
        self.b = World(self.objects, self.bins, list(self.objects)[-1])
        self.rr = mj.Renderer(self.b.m, height=580, width=960)
        self.initial = self.b.d.qpos.copy()
        self.info.setText(
            "物品顺序   "
            + "  /  ".join(CAT[i][0] for i in self.objects)
            + "\n盘 = 托盘    盒 = 收纳盒    立 = 立放    留 = 不动"
        )
        self.logs.clear()
        self.status.setText("等待指令")
        self.metric.setText("初始布局")
        self.draw()

    def draw(self):
        if not self.rr:
            return
        a = self.b.picture(self.rr, self.top.isChecked())
        img = G.QImage(
            a.data, a.shape[1], a.shape[0], a.strides[0], G.QImage.Format_RGB888
        )
        self.view.setPixmap(
            G.QPixmap.fromImage(img).scaled(
                self.view.size(), C.Qt.KeepAspectRatio, C.Qt.SmoothTransformation
            )
        )

    def resizeEvent(self, event):
        self.draw()

    def start(self):
        if self.job or not self.cmd.text().strip():
            return
        self.timer.stop()
        self.frames = []
        self.logs.clear()
        self.seek.setRange(0, 0)
        self.b.d.qpos[:] = self.initial
        mj.mj_forward(self.b.m, self.b.d)
        self.draw()
        self.metric.setText("等待物理验收")
        self.status.setText("规划与预演中…")
        for w in self.inputs:
            w.setEnabled(False)
        self.job = j = Job()
        j.objects = self.objects
        j.bins = self.bins
        j.cmd = self.cmd.text().strip()
        j.stop = threading.Event()
        j.note.connect(self.logs.append)
        j.result.connect(self.ready)
        j.start()

    def ready(self, r):
        j = self.job
        j.wait()
        self.job = None
        j.deleteLater()
        for w in self.inputs:
            w.setEnabled(True)
        self.frames, self.final = r if not j.stop.is_set() else ([], "已取消")
        self.status.setText(self.final)
        self.logs.append(self.final)
        self.seek.setRange(0, max(0, len(self.frames) - 1))
        if self.frames:
            self.restart()
        else:
            self.metric.setText("没有可回放的已验收动作")

    def abort(self):
        self.timer.stop()
        if self.job:
            self.job.stop.set()
        self.status.setText("已停止")

    def restart(self):
        if self.frames:
            self.at = 0
            self.timer.start(33)

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
        elif self.frames:
            if self.at >= len(self.frames):
                self.at = 0
            self.timer.start(33)

    def jump(self, v):
        self.timer.stop()
        self.at = v
        self.tick()

    def tick(self):
        if self.at >= len(self.frames):
            self.timer.stop()
            self.metric.setText("已验收步骤回放结束")
            self.status.setText(self.final)
            return
        i, stage, q = self.frames[self.at]
        self.b.d.qpos[:] = q
        mj.mj_forward(self.b.m, self.b.d)
        self.status.setText("仿真回放")
        self.metric.setText(CAT[i][0] + "   /   " + STAGES.get(stage, stage))
        self.draw()
        self.seek.setValue(self.at)
        self.at += 1

    def closeEvent(self, e):
        self.abort()
        if self.job:
            e.ignore()
            C.QTimer.singleShot(250, self.close)
            return
        self.rr.close()
        self.b.close()
        e.accept()


if __name__ == "__main__":
    W.QApplication.setAttribute(C.Qt.AA_EnableHighDpiScaling)
    app = W.QApplication(sys.argv)
    w = Window()
    w.show()
    sys.exit(app.exec_())
