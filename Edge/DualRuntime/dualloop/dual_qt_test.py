"""Headless Qt integration test, including real planner and replay."""
from .dual_ui import *
a=W.QApplication([])
d=Desk()
d.show()
d.wide.setChecked(True)
d.free.setChecked(True)
if '--rod' in sys.argv:
    d.kind.setCurrentIndex(4)
elif '--geometry' in sys.argv:
    d.seed=1301
    d.wide.setChecked(False)
    d.kind.setCurrentIndex(3)
elif '--compound' in sys.argv:
    d.seed=1000
    d.yaw.setValue(-6)
    d.roll.setValue(8)
    d.compound.setChecked(True)
elif '--novel' in sys.argv:
    d.seed=701
    d.novel.setChecked(True)
else:d.prompt.setText('同时抓起绿罐和蓝盒')
def verify():
    print(d.status.text(),d.dag.text(),flush=True)
    if not d.status.text().startswith('通过') or not d.play.isEnabled():
        a.exit(1)
        return
    d.play.click()
    def done():
        if d.timer.isActive():
            C.QTimer.singleShot(200,done)
            return
        print('played',d.n,'frames',flush=True)
        d.grab().save(str(DATA/('rod.png' if d.mode=='rod' else 'geometry.png' if d.mode=='geometry' else 'vision_compound.png' if d.compound.isChecked() else 'vision_novel.png' if d.novel.isChecked() else 'vision_qt.png')))
        d.close()
    C.QTimer.singleShot(500,done)
d.job.finished.connect(verify)
C.QTimer.singleShot(300,d.go.click)
C.QTimer.singleShot(180000,lambda:a.exit(2))
sys.exit(a.exec_())
