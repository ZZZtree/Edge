"""Live local display. The GUI owns no robot transport."""

from PyQt5.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QFrame,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QPixmap, QImage
import sys, time, subprocess, random
from datetime import datetime
from pantry_run import run, DEFAULT, Kitchen, View, START, names, ORDER
from pathlib import Path


class Job(QThread):
    picture = pyqtSignal(object, str, str, str, int)
    log = pyqtSignal(str)
    speech = pyqtSignal(str)

    def __init__(self, text, layout, mode, voice=False):
        super().__init__()
        self.text, self.layout, self.mode, self.voice = text, layout, mode, voice

    def run(self):
        try:
            if self.voice:
                from planner import Voice

                self.log.emit("请说出从左到右的顺序，录音 5 秒")
                audio = subprocess.run(
                    [
                        "arecord",
                        "-q",
                        "-d",
                        "5",
                        "-f",
                        "S16_LE",
                        "-r",
                        "16000",
                        "-c",
                        "1",
                        "-t",
                        "raw",
                    ],
                    stdout=subprocess.PIPE,
                    timeout=8,
                    check=True,
                )
                words = Voice().recognize(audio.stdout)
                if not words:
                    raise ValueError("没有识别到语音，可直接在下方输入")
                self.speech.emit(words)
                self.log.emit("请核对文字后点击开始")
                return
            root = Path("runs") / datetime.now().strftime("kitchen-%Y%m%d-%H%M%S-%f")
            run(
                root,
                self.mode,
                self.text,
                self.layout,
                self.picture.emit,
                self.log.emit,
                self.isInterruptionRequested,
            )
            self.log.emit("记录已保存到 " + str(root))
        except Exception as ex:
            self.log.emit("任务停止   " + str(ex))


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EdgeHarness · 厨房台面整理")
        self.layout0 = START
        self.worker = None
        self.setStyleSheet(
            """
        QWidget{font:15px 'Noto Sans CJK SC';background:#edf2f3;color:#17343e}
        QLabel#title{font-size:23px;font-weight:700}
        QLabel#status{color:#016969;font-weight:600}
        QPlainTextEdit,QLineEdit,QComboBox,QPushButton{background:white;border:1px solid #cbd9dd;border-radius:7px;padding:8px}
        QPlainTextEdit{font-size:14px}
        QPushButton#go{background:#08736b;color:white;font-weight:bold;padding:10px}
        QPushButton:hover{border-color:#098c85} QPushButton:disabled{color:#9caaad}
        QProgressBar{border-radius:3px;border:none;background:#dce5e8}QProgressBar::chunk{background:#0da68e}
        """
        )
        main = QVBoxLayout(self)
        main.setContentsMargins(16, 12, 16, 13)
        top = QHBoxLayout()
        main.addLayout(top)

        def label(text, box, name=""):
            l = QLabel(text)
            l.setObjectName(name)
            box.addWidget(l)
            return l

        label("EdgeHarness   /   厨房台面整理", top, "title")
        top.addStretch()
        label("Marvin 021Pro    ·    双手 + 仿真滑台    ·    MuJoCo", top)
        mid = QHBoxLayout()
        main.addLayout(mid)
        self.screen = label("", mid)
        self.screen.setFixedSize(800, 540)
        side = QVBoxLayout()
        mid.addLayout(side)

        def button(title, box, fn):
            b = QPushButton(title)
            b.clicked.connect(fn)
            box.addWidget(b)
            return b

        label("01    多物体场景", side, "status")
        self.status = label("", side)
        pair = QHBoxLayout()
        side.addLayout(pair)
        self.mix = button("打乱盒子", pair, self.shuffle)
        self.clear = button("重置场景", pair, self.reset)
        label("02    推理模式", side, "status")
        self.mode = QComboBox()
        for title, key in [
            ("G    Harness · 动作即停", "G"),
            ("X    基线 · 完整生成", "X"),
            ("F    Harness · 等量生成", "F"),
            ("X → G    同场景对照", "XG"),
            ("G → X    同场景对照", "GX"),
        ]:
            self.mode.addItem(title, key)
        side.addWidget(self.mode)
        self.phase = label("等待任务", side, "status")
        self.progress = QProgressBar()
        self.progress.setRange(0, 2400)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        side.addWidget(self.progress)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumWidth(337)
        side.addWidget(self.log)
        self.stop = button("停止仿真", side, self.abort)
        self.stop.setEnabled(False)
        label(
            "03    输入三件食品从左到右的目标顺序，第四格用作临时位。每次启动从所选初始布局开始。",
            main,
        )
        bottom = QHBoxLayout()
        main.addLayout(bottom)
        self.prompt = QLineEdit(DEFAULT)
        bottom.addWidget(self.prompt, 1)
        self.voice = button("语音 5 秒", bottom, lambda: self.start(True))
        self.go = button("开始整理", bottom, lambda: self.start(False))
        self.go.setObjectName("go")
        self.prompt.returnPressed.connect(self.go.click)
        self.preview()

    def preview(self):
        r = Kitchen(self.layout0)
        c = View(r)
        try:
            self.display(c.render(), "已就绪", "第三人称 RGB", "", 0)
        finally:
            c.close()
        self.status.setText("起始   " + names(self.layout0))
        self.log.setPlainText(
            "移动咖啡、麦片和茶叶盒。\n保持杯子、调料瓶、果盘和砧板原位。\n\n色框为默认顺序。自定义时以文字为准。\n每次搬运约 12 秒，模型需先预热。"
        )

    def shuffle(self):
        self.layout0 = random.choice(
            [x + (None,) for x in ORDER if x + (None,) != self.layout0]
        )
        self.preview()

    def reset(self):
        self.layout0 = START
        self.prompt.setText(DEFAULT)
        self.preview()

    def display(self, image, label, phase, choices, step):
        pix = QImage(image.data, 800, 540, 3 * 800, QImage.Format_RGB888)
        self.screen.setPixmap(QPixmap.fromImage(pix.copy()))
        self.phase.setText(label + "   " + phase + "   " + choices)
        self.progress.setValue(step)

    def enable(self, ok):
        for b in [self.go, self.prompt, self.mix, self.clear, self.voice, self.mode]:
            b.setEnabled(ok)
        self.stop.setEnabled(not ok)

    def start(self, voice):
        if self.worker or not self.prompt.text().strip() and not voice:
            return
        if not voice:
            self.preview()
        self.log.clear()
        self.enable(False)
        self.worker = Job(
            self.prompt.text(), self.layout0, self.mode.currentData(), voice
        )
        self.worker.picture.connect(self.display)
        self.worker.log.connect(self.log.appendPlainText)
        self.worker.speech.connect(self.prompt.setText)
        self.worker.finished.connect(self.finish)
        self.worker.start()

    def finish(self):
        self.worker.deleteLater()
        self.worker = None
        self.enable(True)

    def abort(self):
        if self.worker:
            self.worker.requestInterruption()
            self.stop.setEnabled(False)
            self.log.appendPlainText("正在等待当前推理或录音结束")

    def closeEvent(self, event):
        if self.worker:
            self.abort()
            event.ignore()
            self.worker.finished.connect(self.close)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Window()
    w.show()
    if "--snapshot" in sys.argv:

        def save():
            w.grab().save("runs/pantry.png")
            app.quit()

        QTimer.singleShot(500, save)
    sys.exit(app.exec_())
