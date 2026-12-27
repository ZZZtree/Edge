"""Offscreen smoke test with the deployed planner and each earlier scene."""
from .dual_ui import W,C,Desk
import sys
app=W.QApplication([])
d=Desk()
d.show()
for i in range(5):
    d.kind.setCurrentIndex(i)
    assert d.view.pixmap() and not d.view.pixmap().isNull()
d.policy.setCurrentIndex(1)
assert d.miss.isVisible() and not d.fault.isVisible()
d.policy.setCurrentIndex(0)
d.fault.setCurrentIndex(d.fault.findData('miss'))
events=[]
d.job.phase.connect(lambda x:events.append(x['caption']))
def check(r):
    print('fault',r.get('halt'),r.get('release'),r.get('run'),events,flush=True)
    assert r.get('halt')=='back' and not r['release'] and not r['ok']
    assert len(events)==7 and d.play.isEnabled()
    def finish():
        if d.timer.isActive():C.QTimer.singleShot(250,finish);return
        assert d.check_index==7 and d.cameraStrip.pixmap() and '未发出' in d.status.text()
        print('PASS',d.n,d.status.text(),flush=True)
        d.close()
    C.QTimer.singleShot(500,finish)
d.job.result.connect(check)
C.QTimer.singleShot(100,d.go.click)
C.QTimer.singleShot(120000,lambda:app.exit(2))
sys.exit(app.exec_())
