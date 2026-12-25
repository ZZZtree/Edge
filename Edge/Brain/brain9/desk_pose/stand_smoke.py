from PoseDesk import *
from PyQt5.QtTest import QTest
app=W.QApplication([])
w=Window()
w.show()
w.layoutNew([[15,10,30],[-145,-105,24],[145,-100,18],[-145,105,68]])
w.cmd.setText("把红色圆柱立起来")
QTest.qWait(400)
w.grab().save(str(HERE/'ui.png'))
print('UI ready')
w.start()
while w.worker is not None:QTest.qWait(100)
print(w.logs.toPlainText(),len(w.frames),getattr(w,'final',''))
w.close()
