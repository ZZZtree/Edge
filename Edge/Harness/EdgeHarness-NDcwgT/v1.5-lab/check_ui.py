from app import *
app=makeApp()
w=Window();w.switch(2);w.showMaximized()
stage=0;start=time.monotonic();ok=False;snaps=set()
def snap(name):
 if name in snaps:return
 snaps.add(name);w.grab().scaledToWidth(1440,Qt.SmoothTransformation).save(name+'.jpg','JPG',94)
def send(text):
 w.fill(text);w.send.click()
def step():
 global stage,ok
 assert time.monotonic()-start<160
 assert not w.sim.failed,w.plan.toPlainText()
 if w.task and stage==1:
  if w.sim.phase=='逆时针旋松' and w.sim.angle>1.5:snap('turn')
  if w.sim.phase=='提盖验收' and w.sim.height>.061:snap('lift')
 if not w.send.isEnabled():return
 if stage:
  print(stage,w.plan.toPlainText(),w.detail,w.timing.text(),flush=True)
 if stage==0:
  snap('idle');send('拧开瓶盖，把盖子放到右托盘')
 elif stage==1:
  assert w.sim.done=={'right'}
  snap('placed')
  w.reset();w.forceBox.setValue(7);send('夹住瓶盖，先不要拧开')
 elif stage==2:
  assert w.sim.held and not w.sim.off and abs(w.sim.normal-7)<.8
  snap('grip');send('旋开瓶盖')
 elif stage==3:
  assert w.sim.off and w.sim.held
  send('把盖子放到左托盘')
 elif stage==4:
  assert w.sim.done=={'left'}
  w.modes[0].click();send('拿起红色块，逆时针旋转90度，再放到左托盘')
 elif stage==5:
  assert w.sim.xyz('red')[0]<-.3 and ('turn_ccw','red') in w.commands
  snap('rotated')
  w.reset();send('把红色块放到绿色块上面')
 else:
  assert w.sim.stacked
  for i in (1,2,3):w.modes[i].click();w.updateStats()
  print('PASS',snaps,flush=True);ok=True;timer.stop();w.close()
 stage+=1
def check():
 try:step()
 except Exception:
  print(w.plan.toPlainText(),flush=True);traceback.print_exc()
  timer.stop();w.close()
timer=QTimer();timer.timeout.connect(check);timer.start(110)
app.exec_()
sys.exit(0 if ok else 1)
