from app import *
app=makeApp()
w=Window();w.showMaximized()
t=time.monotonic();state=0;got=set()
def snap(name):
 w.grab().scaledToWidth(1480,Qt.SmoothTransformation).save(name+'.jpg','JPG',92)
def check():
 global state
 if time.monotonic()-t>300:
  print('Timeout',w.notice.text(),w.plan.toPlainText());w.close();return
 if w.sim.failed:
  print('ERROR',w.plan.toPlainText());w.close();return
 if w.task:
  if w.sim.phase not in got:
   print(state,w.sim.phase,w.sim.stats(),flush=True)
   got.add(w.sim.phase)
  if w.sim.phase=='协同跨越挡板' and abs(w.sim.xyz('beam')[1]+.057)<.06 and 'cross' not in got:
   got.add('cross');snap('cross')
  if w.sim.phase=='收纳至抽屉' and 'drawer' not in got and w.sim.xyz('palm')[0]>.2:
   got.add('drawer');snap('drawer')
 if not w.send.isEnabled():return
 if state==0:
  w.modes[1].click();snap('desk')
  for text in ['清理整张桌子，把东西分类收纳','收好所有文具','把红色印章放进抽屉再关好']:
   print('LLM',text,w.brain.plan(text,None,control.scene(w.sim)))
  w.modes[2].click();snap('pair')
  print('LLM',w.brain.plan('双手合力把长件搬到后面的绿区',None,control.scene(w.sim)))
  print('LLM',w.brain.plan('两只手一起把长件往返搬运一次',None,control.scene(w.sim)))
  w.compare.click();state=1
 elif state==1:
  print('DUAL',w.load.trials,w.plan.toPlainText());snap('results_dual')
  if len(w.load.trials)!=2:timer.stop();w.close();return
  w.modes[1].click();w.reverse.setChecked(True);w.compare.click();state=2
 else:
  print('CLEAN',w.load.trials,w.plan.toPlainText());snap('results_desk')
  timer.stop();w.close()
timer=QTimer();timer.timeout.connect(check);timer.start(285)
sys.exit(app.exec_())
