from FlowDesk import *
from PyQt5.QtTest import QTest
from blue import layout
app=W.QApplication([])
for i in [1,3,2,0]:
 w=Window()
 w.preset(True)
 if i==1:w.layoutNew(layout)
 w.select(i)
 w.cmd.setText('把'+ITEMS[i][1]+('立起来' if i in [0,1] else '上提10厘米，保持不动'))
 QTest.qWait(250)
 t=time.monotonic();w.start()
 while w.worker is not None:QTest.qWait(100)
 print(w.logs.toPlainText(),w.final,round(time.monotonic()-t,2),flush=True)
 print(set(z[0] for z in w.frames),flush=True)
 if w.frames:
  w.timer.stop();w.showFrame(len(w.frames)-1);w.at=len(w.frames);w.tick();QTest.qWait(100)
  w.grab().save(str(HERE/f'flow{i}.png'))
 w.close()
