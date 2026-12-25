"""Headless, same MuJoCo scene, camera and physical checks as the interactive A/B."""
import sys,os,time,traceback
from app import Window,makeApp,QTimer
args=sys.argv[1:] or ['stack:bghcr','stack:rchgb']
class TestWindow(Window):
 def start(self):
  self.view.renderFrame() # scripted task, do not instantiate a second idle planner
app=makeApp()
w=TestWindow()
w.resize(1500,960)
w.show()
run=False;ok=True;start=time.monotonic()
def poll():
 global run,start,ok
 if time.monotonic()-start>800:raise TimeoutError('worker stalled')
 if w.busy:return
 if run:
  if len(w.load.trials)!=len(order):raise RuntimeError(w.plan.toPlainText())
  ok &= all(i['success'] for i in w.load.trials)
  print('END',w.load.results,flush=True)
 if not args:
  timer.stop();w.close();return
 begin()
def begin():
 global run,start,order
 name,order=args.pop(0).split(':')
 assert len(order)==len(set(order)) and set(order)<=set('bhgcrm')
 w.modes[dict(stack=0,full=1,dual=2,bottle=3)[name]].click()
 w.longMode.setChecked(name=='full')
 w.samples.setValue(12)
 w.load.start()
 w.load.sequence=list(order)
 run=True;start=time.monotonic()
 print('BEGIN',name,order,w.load.results,flush=True)
def checked():
 global ok
 try:poll()
 except Exception:traceback.print_exc();ok=False;timer.stop();w.close()
timer=QTimer();timer.timeout.connect(checked)
QTimer.singleShot(350,lambda:timer.start(120))
app.exec_()
sys.exit(0 if ok and not args else 1)
