"""Run paired UI benchmarks. No user input or capture of other windows."""
from app import *
app=makeApp();w=Window();w.showMaximized()
seq=[(0,False),(3,True),(0,True),(3,False)]
if '--single' in sys.argv:seq=seq[:2]
if '--stack' in sys.argv:seq=[(0,False),(0,True)]
if '--bottle' in sys.argv:seq=[(3,False),(3,True)]
if '--once' in sys.argv:seq=seq[:1]
if '--no-gate' in sys.argv:w.guard.setChecked(False)
i=0;running=False;t=time.monotonic();snaps=set();ok=True
def snap(k):
 if k in snaps:return
 snaps.add(k);w.grab().scaledToWidth(1440,Qt.SmoothTransformation).save(k+'.jpg','JPG',93)
def poll():
 global i,running,ok,t
 if time.monotonic()-t>185:raise TimeoutError(w.plan.toPlainText())
 if running and w.load.active:
  s=w.sim
  if free(s) and s.lifted and s.held:snap('lift-stack')
  if free(s) and s.phase=='预测并提起' and len(s.pred)>3:snap('prediction')
  if isinstance(s,Lid) and s.phase=='垫入瓶盖':snap('insert')
  if isinstance(s,Lid) and s.phase=='检验独立支撑':snap('support')
 if w.busy or not w.brain.ready:return
 if running:
  print('REPORT',w.load.results,w.plan.toPlainText(),flush=True)
  assert len(w.load.trials)==2
  ok=ok and all(x['success'] for x in w.load.trials)
  snap('result-'+w.load.scenario)
  w.openReports();w.dialog.grab().save('report-'+w.load.scenario+'.png');w.dialog.close()
  i+=1;running=False
  if i>=len(seq):timer.stop();w.close();return
 mode,reverse=seq[i];w.modes[mode].click();w.reverse.setChecked(reverse)
 if '--custom' in sys.argv:
  w.fill('把红色方块放在绿色块上，再从侧面夹起绿色块');w.custom.click()
 else:w.compare.click()
 assert w.busy
 running=True;t=time.monotonic()
 print('BEGIN',i,mode,reverse,getattr(w.load,'results','Qwen'),flush=True)
def check():
 global ok
 try:poll()
 except Exception:traceback.print_exc();ok=False;timer.stop();w.close()
timer=QTimer();timer.timeout.connect(check);timer.start(170)
app.exec_();sys.exit(0 if ok and i==len(seq) else 1)
