"""Randomized six-body MotionRuntime lab. No hardware output."""

from StorageDesk import Window, C, G, W, STYLE, btn, label, line, STAGES, HERE
from crowded import *
import random, threading


class ReplayWorld(World):
    def picture(self, rr, top=False):
        if getattr(self, "sensor", -1) >= 0:
            if self.rend is None:
                self.rend = mj.Renderer(self.m, height=300, width=400)
            self.rend.update_scene(self.d, camera="view%d" % self.sensor)
            return self.rend.render()
        camera = mj.MjvCamera()
        mj.mjv_defaultCamera(camera)
        camera.lookat[:] = T + [-0.03, 0, 0.065]
        camera.distance = 0.96 if top else 1.02
        camera.azimuth = 90 if top else 241
        camera.elevation = -89.9 if top else -45
        rr.update_scene(self.d, camera=camera)
        return rr.render()


class Trial(C.QThread):
    note = C.pyqtSignal(str)
    result = C.pyqtSignal(object)

    def run(self):
        b = None
        try:
            b = World(self.objects, self.bins, self.i)
            b.vision = "marked" if self.mode==0 else "raw"
            b.remember = self.mode>=2
            b.rig_policy={4:"priority",5:"adaptive",6:"top"}.get(self.mode,"original")
            if self.mode==3:
                if not hasattr(Trial,"svc"):
                    import subprocess,os
                    self.note.emit("校验 F2G 权重并加载模型，首次使用可能需要下载")
                    folder=Path(__file__).resolve().parent
                    subprocess.run(["bash",str(folder/"pose_env.sh")],check=True)
                    sys.path[:0]=[str(folder/"f2g/src"),str(folder/"f2g/lib")]
                    os.environ["F2G_RADIO_REPOSITORY"]=str(folder/"f2g/RADIO")
                    os.environ["F2G_RADIO_CHECKPOINT"]="/dev/shm/edgepose/radio-v2.5-l_half.pth.tar"
                    from pose_service import Service
                    Trial.svc=Service()
                b.refine=Trial.svc.refine
            frames = []
            mark = 0

            def frame(stage, d):
                nonlocal mark
                if self.stop.is_set():
                    raise InterruptedError()
                if stage == "reset":
                    frames.clear()
                    mark = 0
                elif stage == "held":
                    mark = len(frames)
                elif stage == "retry":
                    del frames[mark:]
                else:
                    frames.append((self.i, stage, d.qpos.copy()))

            def note(s):
                if self.stop.is_set():
                    raise InterruptedError()
                self.note.emit(s)

            r = run_one(b, self.action, self.policy, frame, note)
            if self.mode>=4 and r.get("obs"):
                obs=r["obs"]
                weight=1.0 if self.mode==6 else obs.get("top_weight",0.)
                self.note.emit(f"初始中心顶部权重 {weight:.0%} · 左腕/右腕/顶部像素 {obs['pixels']}")
            if r["ok"]:
                self.note.emit(f"成功轨迹 · 旁物采样最大位移 {r['peak_mm']:.2f} mm")
            else:
                for v in r["trace"]:
                    if v["post"]:
                        self.note.emit("放置 · " + ", ".join(v["post"]))
                frames.clear()
            status = {
                "vision": "视觉定位未通过",
                "grasp": "抓取或持物运动未通过",
                "placement": "放置或旁物检查未通过",
                "done": "任务通过",
            }[r["stage"]]
            self.result.emit((frames, f"{status} · {r['sec']:.1f} s"))
        except InterruptedError:
            self.result.emit(([], "已取消"))
        except Exception as exc:
            self.result.emit(([], str(exc)))
        finally:
            if b:
                b.close()


class Lab(Window):
    def __init__(self):
        W.QWidget.__init__(self)
        self.setWindowTitle("BrainDesk · 六物体随机测试")
        self.setWindowIcon(G.QIcon(str(HERE / "desk.png")))
        self.setStyleSheet(STYLE)
        self.resize(1280, 805)
        self.job = self.rr = self.b = None
        self.frames = []
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.next = C.QTimer(self)
        self.next.setSingleShot(True)
        self.next.timeout.connect(self.random_run)
        root = W.QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        self.status = label("等待测试", "h")
        self.top = W.QCheckBox("俯视")
        self.camera_select = W.QComboBox()
        self.camera_select.addItems(["全景回放","左腕 RGB","右腕 RGB","顶部 RGB"])
        self.camera_select.currentIndexChanged.connect(self.draw)
        root.addLayout(
            line(
                label("BrainDesk   /   六物体随机测试", "title"),
                label("MotionRuntime  ·  MuJoCo", "muted"),
                None,
                btn("双臂协作", lambda: C.QProcess.startDetached("/home/rock/Edge/DualRuntime/dualloop/open_dual.sh", [])),
                self.status,
                self.camera_select,
            )
        )
        main = W.QHBoxLayout()
        root.addLayout(main, 1)
        left = W.QVBoxLayout()
        main.addLayout(left, 1)
        self.view = W.QLabel()
        self.view.setMinimumSize(510, 380)
        self.view.setAlignment(C.Qt.AlignCenter)
        self.view.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Ignored)
        left.addWidget(self.view, 1)
        self.metric = label("", "h")
        left.addLayout(
            line(
                self.metric,
                None,
                btn("播放 / 暂停", self.toggle),
                btn("重播", self.restart),
            )
        )
        self.seek = W.QSlider(C.Qt.Horizontal)
        self.seek.sliderMoved.connect(self.jump)
        left.addWidget(self.seek)
        self.cmd = label("", "h")
        self.go = btn("运行本轮", self.start, "go")
        self.stop = btn("停止", self.abort, "stop")
        left.addLayout(line(self.cmd, None, self.go, self.stop))
        left.addWidget(
            label(
                "每轮重置仿真。随机任务直接传给 MotionRuntime，仅回放通过物理检查的轨迹。",
                "muted",
            )
        )
        panel = W.QWidget()
        panel.setFixedWidth(350)
        main.addWidget(panel)
        right = W.QVBoxLayout(panel)
        right.setSpacing(10)
        right.addWidget(label("可复现的随机场景", "h"))
        self.seed = W.QSpinBox()
        self.seed.setRange(0, 99999)
        self.seed.setPrefix("种子  ")
        self.seed.setValue(3)
        self.seed.valueChanged.connect(self.reset)
        rnd = btn("随机并执行", self.random_run)
        right.addLayout(line(self.seed, rnd))
        self.auto = W.QCheckBox("连续随机测试")
        right.addWidget(self.auto)
        self.auto.toggled.connect(lambda x: None if x else self.next.stop())
        self.policy = W.QComboBox()
        self.policy.addItems(["收纳基线", "整臂 + 经验候选", "基线失败后补搜"])
        right.addWidget(self.policy)
        self.vision=W.QComboBox()
        self.vision.addItems(["辅助标记 · 对照","原始 RGB-D","原始 RGB-D + 空间记忆","空间记忆 + F2G 融合","顶部优先 80% + 记忆","顶部自适应 + 记忆","仅顶部 + 记忆"])
        self.vision.setCurrentIndex(1)
        right.addWidget(self.vision)
        self.solo = W.QCheckBox("移除其他五件物品，保留容器")
        self.solo.toggled.connect(self.reset)
        right.addWidget(self.solo)
        self.target = W.QComboBox()
        self.target.addItems([CAT[i][0] for i in IDS])
        self.target.currentIndexChanged.connect(self.build)
        self.action = W.QComboBox()
        self.action.addItems(ACTIONS + ["立放"])
        self.action.currentIndexChanged.connect(self.describe)
        right.addLayout(line(self.target, self.action))
        self.info = label("", "muted")
        right.addWidget(self.info)
        self.inputs = [
            self.go,
            self.seed,
            rnd,
            self.policy,
            self.vision,
            self.solo,
            self.target,
            self.action,
        ]
        right.addWidget(label("本轮记录", "h"))
        self.logs = W.QTextEdit()
        self.logs.setReadOnly(True)
        right.addWidget(self.logs, 1)
        self.reset()

    def random_run(self):
        if self.job:
            return
        self.seed.setValue((self.seed.value() + random.randint(1, 99999)) % 100000)
        self.start()

    def reset(self):
        self.all_objects, self.bins, i, a = sample(self.seed.value())
        for w, v in [
            (self.target, IDS.index(i)),
            (self.action, (ACTIONS + ["立放"]).index(a)),
        ]:
            w.blockSignals(True)
            w.setCurrentIndex(v)
            w.blockSignals(False)
        self.build()

    def draw(self, *_):
        if self.b:
            self.b.sensor = self.camera_select.currentIndex()-1
        super().draw()

    def build(self):
        self.i = IDS[self.target.currentIndex()]
        self.objects = (
            {self.i: self.all_objects[self.i]}
            if self.solo.isChecked()
            else self.all_objects
        )
        if self.rr:
            self.rr.close()
            self.b.close()
        self.b = ReplayWorld(self.objects, self.bins, self.i)
        self.b.m.geom_rgba[self.b.m.geom_bodyid == self.b.m.body("table").id] = [
            0.62,
            0.52,
            0.4,
            1,
        ]
        self.rr = mj.Renderer(self.b.m, height=580, width=960)
        self.initial = self.b.d.qpos.copy()
        self.describe()

    def describe(self):
        self.timer.stop()
        self.next.stop()
        self.frames = []
        self.seek.setRange(0, 0)
        self.logs.clear()
        self.metric.setText("初始布局")
        self.status.setText("等待测试")
        self.b.d.qpos[:] = self.initial
        mj.mj_forward(self.b.m, self.b.d)
        self.draw()
        x, y, a = self.objects[self.i]
        self.info.setText(f"目标位置 ({x}, {y}) mm   ·   朝向 {a}°")
        self.cmd.setText(
            CAT[self.i][0]
            + "  /  "
            + [
                "抬升 100 mm",
                "抬升后右移 100 mm",
                "放入红色收纳盒",
                "放到蓝色托盘",
                "杯子立放到托盘",
            ][self.action.currentIndex()]
        )

    def start(self):
        if self.job:
            return
        self.describe()
        if self.action.currentText() == "立放" and self.i != 105:
            self.logs.append("立放测试请选带把手的杯子")
            return
        self.job = j = Trial()
        j.mode=self.vision.currentIndex()
        self.logs.append(self.vision.currentText())
        j.i = self.i
        j.objects = self.objects
        j.bins = self.bins
        j.action = self.action.currentText()
        j.policy = ["base", "new", "union"][self.policy.currentIndex()]
        self.logs.append(self.cmd.text() + " · " + str(self.seed.value()))
        self.status.setText("仿真预演中…")
        for w in self.inputs:
            w.setEnabled(False)
        j.stop = threading.Event()
        j.note.connect(self.logs.append)
        j.result.connect(self.ready)
        j.start()

    def ready(self, r):
        super().ready(r)
        if not self.frames and self.auto.isChecked():
            self.next.start(1600)

    def tick(self):
        if self.at >= len(self.frames):
            self.timer.stop()
            self.status.setText(self.final)
        else:
            i, stage, q = self.frames[self.at]
            self.b.d.qpos[:] = q
            mj.mj_forward(self.b.m, self.b.d)
            self.status.setText("仿真回放")
            self.metric.setText(
                CAT[i][0]
                + " / "
                + ("通过验收" if stage == "end" else STAGES.get(stage, stage))
            )
            self.draw()
            self.seek.setValue(self.at)
            self.at += 1
        if (
            not self.timer.isActive()
            and self.at >= len(self.frames)
            and self.auto.isChecked()
        ):
            self.next.start(1200)

    def abort(self):
        self.auto.setChecked(False)
        self.next.stop()
        super().abort()


if __name__ == "__main__":
    W.QApplication.setAttribute(C.Qt.AA_EnableHighDpiScaling)
    app = W.QApplication(sys.argv)
    w = Lab()
    w.show()
    status=app.exec_()
    if hasattr(Trial,"svc"):Trial.svc.queue.close()
    sys.exit(status)
