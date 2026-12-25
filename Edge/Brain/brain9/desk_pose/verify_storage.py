from StorageDesk import *
from PyQt5.QtTest import QTest

app = W.QApplication([])
w = Window()
for n in map(int, sys.argv[1:]):
    w.choose(n - 1)
    QTest.qWait(100)
    w.start()
    while w.job:
        QTest.qWait(100)
    print(n, w.logs.toPlainText(), flush=True)
    w.timer.stop()
    if w.frames:
        w.jump(len(w.frames) - 1)
        w.tick()
        w.grab().save(str(HERE / f"put{n}.png"))
w.close()
