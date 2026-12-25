"""Run a fourth instruction via the interactive path, with an unseen pair of parameters."""

from app import QApplication, Lab, QTimer
import sys, time

app = QApplication(sys.argv)
w = Lab()
w.show()
w.prompt.setText("双手托起红块，抬高六点五厘米，等1.75秒再放下")
w.ask(False)
ok = False
start = time.monotonic()


def check():
    global ok
    if not w.busy() or time.monotonic() - start > 120:
        timer.stop()
        print(w.prompt.text(), w.plan, w.score.text(), w.notice.text())
        ok = (
            w.plan["height_mm"] == 65
            and w.plan["hold_ms"] == 1750
            and w.score.text().startswith("通过")
        )
        w.close()


timer = QTimer()
timer.timeout.connect(check)
timer.start(150)
app.exec_()
sys.exit(0 if ok else 1)
