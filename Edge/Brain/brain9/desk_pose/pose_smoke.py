from PoseDesk import *
from PyQt5.QtTest import QTest
app=W.QApplication([])
w=Window()
w.show()
w.layoutNew([[15,10,-70],[-111,-58,24],[125,-64,18],[-104,85,68]])
QTest.qWait(400)
w.grab().save(str(HERE/'ui.png'))
print('UI ready')
w.start()
while w.worker is not None:QTest.qWait(100)
print(w.logs.toPlainText(),len(w.frames),getattr(w,'final',''))
w.close()
