"""Qt command path smoke test, with the real local Qwen process."""

import sys, time
from app import QApplication, Lab, QTimer

app = QApplication(sys.argv)
w = Lab()
w.show()
ok = False
observed = False
t = time.monotonic()


def check():
    global ok, observed
    if w.cycle:
        observed = True
    if time.monotonic() - t > 160 or not w.busy():
        timer.stop()
        print(w.notice.text(), w.score.text())
        ok = observed and w.score.text().startswith("通过")
        w.close()


w.ask(False)
timer = QTimer()
timer.timeout.connect(check)
timer.start(200)
app.exec_()
sys.exit(0 if ok else 1)
