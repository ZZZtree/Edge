"""Local operator controls for randomized, interruptible kitchen trials."""

import sys, random
from queue import Queue
from datetime import datetime
from PyQt5.QtWidgets import (
    QWidget,
    QApplication,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QSpinBox,
    QComboBox,
    QPlainTextEdit,
    QProgressBar,
    QLineEdit,
)
from PyQt5.QtCore import QTimer, QThread, pyqtSignal
from PyQt5.QtGui import QPixmap, QImage
from cleanup_run import Room, View, NAMES, run, spec, title, Path


class Trial(QThread):
    note = pyqtSignal(str)
    frame = pyqtSignal(object, str, str, str, int)

    def __init__(self, seed, mode, initial, demo):
        super().__init__()
        self.seed, self.mode, self.initial, self.demo = seed, mode, initial, demo
        self.messages = Queue()

    def run(self):
        path = Path("runs") / datetime.now().strftime("cleanup-%Y%m%d-%H%M%S-%f")
        try:
            results = run(
                path,
                [self.seed],
                self.mode,
                self.initial,
                self.demo,
                self.frame.emit,
                self.note.emit,
                self.isInterruptionRequested,
                self.messages if len(self.mode) == 1 else None,
            )
            self.note.emit(
                f"通过 {sum(v['ok'] for v in results)} / {len(results)}   ·   {path}"
            )
        except Exception as e:
            self.note.emit("停止    " + str(e))


def image(frame):
    return QPixmap.fromImage(
        QImage(frame.data, 800, 540, 2400, QImage.Format_RGB888).copy()
    )


class Desk(QWidget):
    def __init__(self):
        super().__init__()
        self.job = None
        self.setWindowTitle("EdgeHarness · 杂乱厨房清理")
        self.setStyleSheet(
            """
        QWidget{background:#eff3f4;color:#173443;font:15px 'Noto Sans CJK SC'}
        QLabel#title{font-size:24px;font-weight:bold}
        QLabel#mark{color:#007668;font-weight:600}
        QComboBox,QLineEdit,QPlainTextEdit,QSpinBox,QPushButton{background:white;border:1px solid #ccdade;border-radius:7px;padding:7px}
        QPushButton#go{background:#08766a;color:white;font-weight:bold}
        QPushButton:hover{border-color:#157e72}QPushButton:disabled{background:#e1e7e9;color:#99a5ad}
        QProgressBar{background:#d7e1e4;border:none}QProgressBar::chunk{background:#0b9682}
        QPlainTextEdit{font-size:14px}"""
        )
        main = QVBoxLayout(self)
        main.setContentsMargins(15, 10, 15, 12)

        def row(where):
            h = QHBoxLayout()
            where.addLayout(h)
            return h

        def label(box, text, style=""):
            l = QLabel(text)
            l.setObjectName(style)
            box.addWidget(l)
            return l

        def btn(box, text, fn):
            b = QPushButton(text)
            b.clicked.connect(fn)
            box.addWidget(b)
            return b

        top = row(main)
        label(top, "EdgeHarness   /   杂乱厨房清理", "title")
        top.addStretch()
        label(top, "MARVIN   ·   双手滑台     /     RGB 双视角     /     MuJoCo")
        middle = row(main)
        left = QVBoxLayout()
        middle.addLayout(left)
        self.screen = label(left, "")
        self.screen.setFixedSize(800, 540)
        self.phase = label(left, "", "mark")
        self.bar = QProgressBar()
        self.bar.setRange(0, 2400)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        left.addWidget(self.bar)
        right = QVBoxLayout()
        middle.addLayout(right)
        label(right, "01    初始布局与遮挡", "mark")
        layout = row(right)
        self.seed = QSpinBox()
        self.seed.setRange(0, 999999)
        self.seed.setValue(66)
        self.seed.setPrefix("种子  ")
        layout.addWidget(self.seed)
        self.shuffle = btn(
            layout, "随机布局", lambda: self.seed.setValue(random.randrange(1000000))
        )
        self.angle = btn(layout, "切换视角", self.next_view)
        self.index = 0
        self.summary = label(right, "")
        label(right, "02    哪类食品放进抽屉？其余放蓝盘", "mark")
        self.food = QComboBox()
        self.food.addItems([title(i) for i in range(3)])
        self.food.setCurrentIndex(1)
        right.addWidget(self.food)
        self.mode = QComboBox()
        self.mode.addItems(
            [
                "G    Harness · 实时改令",
                "X    基线 · 实时改令",
                "X → G    同种子对照 · 预设改令",
            ]
        )
        right.addWidget(self.mode)
        self.switch = QComboBox()
        self.switch.addItems(
            ["手动改令 / 保持原目标"] + ["首次夹持时改为" + n + "进抽屉" for n in NAMES]
        )
        self.switch.setCurrentIndex(3)
        right.addWidget(self.switch)
        actions = row(right)
        self.start = btn(actions, "开始清理", self.launch)
        self.start.setObjectName("go")
        self.stop = btn(actions, "停止仿真", self.halt)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumWidth(347)
        right.addWidget(self.log)
        label(
            main,
            "03    临时改令     ·     单模式可在运行中更改抽屉目标。夹持确认前可改道，开始横移后会在下次复核时重排。",
            "mark",
        )
        change = row(main)
        self.text = QLineEdit()
        self.text.setPlaceholderText("例如   改成咖啡进抽屉")
        change.addWidget(self.text)
        self.apply = btn(change, "提交改令", self.send_text)
        self.text.returnPressed.connect(self.apply.click)
        self.buttons = [
            btn(change, n + "进抽屉", lambda _, k=i: self.revise(k))
            for i, n in enumerate(NAMES)
        ]
        self.seed.valueChanged.connect(self.preview)
        self.unlock()
        self.preview()

    def next_view(self):
        self.index = (self.index + 1) % 3
        self.preview()

    def preview(self):
        cfg = spec(self.seed.value())
        r = Room(cfg)
        c = View(r)
        try:
            self.screen.setPixmap(image(c.render([0, 3, 2][self.index])))
            xy, missing = c.observe()
        finally:
            c.close()
        self.bar.setValue(0)
        self.phase.setText(
            ["全景观察", "低角度 · 检查遮挡", "俯视复核"][self.index]
            + "   /   侧视缺失   "
            + ("、".join(NAMES[i] for i in missing) or "无")
        )
        self.summary.setText(
            "俯视定位   "
            + "  ·  ".join(NAMES[k] for k in sorted(xy, key=lambda k: xy[k][1]))
        )
        self.log.setPlainText(
            f"摩擦系数 {cfg['mu']:.3f}    ·    平移随机扰动\n先拉开右侧抽屉，再逐件分拣。\n同步运行千问、视觉检测和语音识别。\n首次启动需要预热。"
        )

    def send_text(self):
        import re

        found = re.fullmatch(
            r"(?:改成|改为|把|将)?(咖啡|麦片|茶叶)(?:放进|放入|进|放到)抽屉[。！]?",
            self.text.text().strip(),
        )
        if not found:
            self.log.appendPlainText("未识别。请使用「咖啡进抽屉」等明确指令。")
            return
        self.revise(NAMES.index(found[1]))
        self.text.clear()

    def revise(self, k):
        if self.job and len(self.job.mode) == 1:
            self.job.messages.put(k)
            self.log.appendPlainText("待处理    " + NAMES[k] + "进抽屉")

    def enable(self, busy, interactive=False):
        for w in [
            self.mode,
            self.start,
            self.food,
            self.seed,
            self.switch,
            self.angle,
            self.shuffle,
        ]:
            w.setEnabled(not busy)
        self.stop.setEnabled(busy)
        for w in self.buttons + [self.text, self.apply]:
            w.setEnabled(interactive)

    def unlock(self):
        if self.job:
            self.job.deleteLater()
        self.job = None
        self.enable(False)

    def launch(self):
        self.index = 0
        self.preview()
        self.log.clear()
        mode = ["G", "X", "XG"][self.mode.currentIndex()]
        self.enable(True, len(mode) == 1)
        self.job = Trial(
            self.seed.value(),
            mode,
            self.food.currentIndex(),
            self.switch.currentIndex() - 1 if self.switch.currentIndex() else None,
        )
        self.job.note.connect(self.log.appendPlainText)
        self.job.frame.connect(self.show_frame)
        self.job.finished.connect(self.unlock)
        self.job.start()

    def show_frame(self, im, label, phase, choice, tick):
        self.screen.setPixmap(image(im))
        self.phase.setText(
            label + "     /     " + phase + "     /     千问校验  " + choice
        )
        self.bar.setValue(tick)

    def halt(self):
        if self.job:
            self.job.requestInterruption()
            self.log.appendPlainText("等待当前操作停止")
            self.enable(True)
            self.stop.setEnabled(False)

    def closeEvent(self, event):
        if self.job:
            self.halt()
            event.ignore()
            self.job.finished.connect(self.close)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Desk()
    w.show()
    if "--snapshot" in sys.argv:

        def save():
            w.grab().save("runs/Cleanup-ui.png")
            app.quit()

        QTimer.singleShot(300, save)
    sys.exit(app.exec_())
