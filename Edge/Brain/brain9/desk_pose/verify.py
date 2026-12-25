from PoseDesk import *
from PyQt5.QtTest import QTest
app=W.QApplication([])
w=Window()
w.show()
w.demoStand.click()
QTest.qWait(400)
w.grab().save(str(HERE/'ui.png'))
print('UI ready')
w.start()
while w.worker is not None:QTest.qWait(100)
print(w.logs.toPlainText(),len(w.frames),getattr(w,'final',''))
assert w.real and "立放成功" in w.final
w.close()
