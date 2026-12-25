from PoseDesk import *
from PyQt5.QtTest import QTest
app=W.QApplication([])
for i in [3,2]:
 w=Window()
 w.preset(True)
 w.select(i)
 w.cmd.setText("把"+ITEMS[i][1]+"上提10厘米，保持不动")
 QTest.qWait(400)
 w.start()
 while w.worker is not None:QTest.qWait(100)
 print(w.logs.toPlainText(),len(w.frames),getattr(w,'final',''),flush=True)
 if w.frames:
  q=np.array([q[27:34] for _,q in w.frames])
  print('joint span deg',np.ptp(np.rad2deg(q),axis=0),'max abs J7',np.rad2deg(abs(q[:,6])).max())
  w.timer.stop()
  w.showFrame(len(w.frames)-1);w.at=len(w.frames);w.tick();QTest.qWait(200)
  w.draw()
  w.grab().save(str(HERE/f'slant_end{i}.png'))
 w.close()
