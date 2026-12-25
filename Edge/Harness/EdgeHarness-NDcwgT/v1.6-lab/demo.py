"""Natural-language smoke test and optional timestamped window capture."""
from app import *
app=makeApp()
w=Window();w.showMaximized()
base=time.monotonic();state=0;due=None;origin=None;done=False
record='--record' in sys.argv
folder=ROOT/'preview'
if record:folder.mkdir(exist_ok=False)
def snap(name):
 w.grab().save(name+'.jpg','JPG',94)
def task(text):
 global due
 w.fill(text)
 due=time.monotonic()+.7
def tick():
 global state,due,origin,done
 now=time.monotonic()
 assert now-base<180
 if origin is None:
  if not w.send.isEnabled():return
  origin=now
 if record:w.grab().save(str(folder/('%07d.jpg'%round((now-origin)*1000))),'JPG',85)
 if due:
  if now>=due:
   due=None;w.send.click()
  return
 if w.sim.failed:raise ValueError(w.plan.toPlainText())
 if not w.send.isEnabled():return
 if state:
  print(state,w.prompt,w.brain.last['raw'],w.plan.toPlainText(),w.timing.text(),flush=True)
 if state==0:
  task('把红色方块放在绿色块上，再从侧面夹起绿色块')
 elif state==1:
  assert w.sim.lifted and w.sim.payload=='red'
  snap('demo-grip');task('把它放到左托盘')
 elif state==2:
  assert not w.sim.held and w.sim.xyz('green')[0]<-.3
  snap('demo-stack');w.modes[3].click()
  task('抬起瓶身，把瓶盖垫在瓶底，再放下瓶身')
 else:
  assert w.sim.checked
  snap('demo-lid')
  w.modes[0].click();w.shuffle.click();assert w.sim.layout==1
  w.openReports();w.dialog.grab().save('history.png');w.dialog.close()
  done=True;timer.stop();w.close()
 state+=1
def check():
 try:tick()
 except Exception:traceback.print_exc();timer.stop();w.close()
timer=QTimer();timer.timeout.connect(check);timer.setTimerType(Qt.PreciseTimer);timer.start(68 if record else 200)
app.exec_();sys.exit(0 if done else 1)
