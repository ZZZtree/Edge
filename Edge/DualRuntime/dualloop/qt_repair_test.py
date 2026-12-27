from .dual_ui import *
app=W.QApplication([])
d=Desk()
d.kind.setCurrentIndex(6)
d.show()
if "--wide" in sys.argv:d.offsetBox.setCurrentIndex(1)
d.layoutSeed.setValue(8202)
original=d.initial.copy()
goal=d.w.goals.copy()
positions=d.w.items.copy()
d.shuffle.click()
assert d.seed!=8202 and d.w.items!=positions and d.w.goals==goal
d.layoutSeed.setValue(8202)
assert np.allclose(original,d.initial) and d.w.items==positions
print('seed restore',positions,flush=True)
def check(r):
    print('RESULT',r['run'],r.get('error'),r['ok'],d.status.text(),flush=True)
    assert r['rgb_only'] and r['chunks']>0 and r['graph'] and r['points']
    assert np.allclose(d.frames[0][-42:],original[-42:],atol=.005)
    assert d.play.isEnabled()
    d.play.click()
    d.timer.setInterval(5)
    def finish():
        if d.timer.isActive():C.QTimer.singleShot(300,finish);return
        assert d.check_index==len(r['points']) and d.shuffle.isEnabled()
        assert not d.cameraStrip.pixmap().isNull()
        print('PASS',d.n,d.check_index,d.dag.text(),flush=True)
        d.kind.setCurrentIndex(4)
        assert not d.layoutSeed.isVisible()
        d.close()
    C.QTimer.singleShot(400,finish)
d.job.result.connect(check)
d.job.finished.connect(lambda:print('finished',d.status.text(),flush=True))
C.QTimer.singleShot(500,d.go.click)
C.QTimer.singleShot(145000,lambda:app.exit(2))
sys.exit(app.exec_())
