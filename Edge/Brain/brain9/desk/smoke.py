from BrainDesk import *
from PyQt5.QtTest import QTest
app=W.QApplication([])
w=Window()
w.show()
QTest.qWait(400)
w.grab().save(str(HERE/'ui.png'))
print('UI ready')
w.start()
while w.worker is not None:QTest.qWait(100)
print(w.logs.toPlainText(),len(w.frames),getattr(w,'final',''))
w.close()
