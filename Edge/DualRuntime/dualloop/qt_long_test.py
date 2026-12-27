from .dual_ui import W,C,Desk
import sys
app=W.QApplication([])
d=Desk()
d.policy.setCurrentIndex(2)
d.kind.setCurrentIndex(4)
d.show()
assert d.long and d.rodX.isVisible()
if '--miss' in sys.argv:d.fault.setCurrentIndex(d.fault.findData('miss'))
def check(r):
    print('RESULT',r.get('raw'),r.get('run'),r.get('halt'),r.get('score'),r.get('landing_mm'),d.status.text(),flush=True)
    if '--miss' in sys.argv:assert r.get('halt')=='back' and not r['release']
    else:assert r.get('ok') and r['score']
    def finish():
        if d.timer.isActive():C.QTimer.singleShot(200,finish);return
        assert d.check_index==len(r['events'])
        print('PASS',d.n,d.check_index,d.dag.text(),flush=True)
        d.close()
    C.QTimer.singleShot(300,finish)
d.job.result.connect(check)
d.job.finished.connect(lambda:print('finished',d.status.text(),flush=True))
C.QTimer.singleShot(100,d.go.click)
C.QTimer.singleShot(115000,lambda:app.exit(2))
sys.exit(app.exec_())
