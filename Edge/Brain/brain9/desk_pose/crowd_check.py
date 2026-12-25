from CrowdDesk import *
from PyQt5.QtTest import QTest
app=W.QApplication([])
w=Lab()
for n in map(int,sys.argv[1:]):
 w.seed.setValue(n);w.policy.setCurrentIndex(1);QTest.qWait(100);w.start()
 while w.job:QTest.qWait(80)
 print(n,w.final,len(w.frames),flush=True)
 if w.frames:
  w.timer.stop()
  np.savez_compressed(HERE/f'run{n}.npz',q=[t[2] for t in w.frames],stages=[t[1] for t in w.frames],initial=w.initial)
  w.jump(len(w.frames)-1);w.tick()
  w.grab().save(str(HERE/f'run{n}.png'))
w.close()
