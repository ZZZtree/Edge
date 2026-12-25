from app import *
app=makeApp()
w=Window();w.showMaximized()
passed=False;stage=0;t=time.monotonic()
def check():
 global stage,passed
 if time.monotonic()>t+120:
  print('timed out');timer.stop();w.close();return
 if w.sim.failed:print('failure',w.plan.toPlainText());timer.stop();w.close();return
 if not w.send.isEnabled():return
 if stage:
  print(w.detail,flush=True)
 if stage==0:
  w.fill('把红色块放到绿色块上面');w.send.click()
 elif stage==1:
  print(w.plan.toPlainText(),w.sim.xyz('red'),w.sim.xyz('green'),w.sim.stacked,flush=True)
  assert w.sim.stacked and w.commands==[('pick','red'),('on','green')]
  w.inspect.click()
  for d in w.findChildren(QDialog):
   d.grab().save('output.png')
   d.close()
  w.view.cam.distance=.89;w.view.cam.lookat[:]=[-.03,-.02,.115];w.view.renderFrame()
  w.grab().scaledToWidth(1480,Qt.SmoothTransformation).save('stack.jpg','JPG',93)
  w.reset()
  for v in ['把绿色块叠在红色块上','把蓝色罐子放到绿色块的上面','把蓝色罐子放在黄色小球左边','拿起蓝罐子','抓住黄色小球放在右托盘']:
   a=w.brain.plan(v,None,control.scene(w.sim))
   print('COMMAND',v,a,flush=True)
   q=Free()
   for c in control.expand(q,a):
    for _ in control.run(q,c):pass
   print('PHYSICS',q.stacked,q.held,q.xyz(a[0][1]),flush=True)
  w.modes[1].click();w.fill('拉开抽屉，把红色印章放进去，再关上');w.send.click()
 elif stage==2:
  print(w.plan.toPlainText(),w.sim.done,w.sim.rail(),flush=True)
  assert w.sim.done=={'red'} and w.sim.rail()<.01
  w.reset()
  for v in ['清理整张桌子，把东西分类收纳','收好所有文具','把红色印章放进抽屉再关好']:
   a=w.brain.plan(v,None,control.scene(w.sim));print('PLAN',v,a,flush=True)
  w.modes[2].click();w.fill('双手把长件搬到绿区');w.send.click()
 else:
  print(w.plan.toPlainText(),w.sim.done,w.sim.stats(),flush=True)
  assert w.sim.done=={'out'}
  for v in ['把长件送回前方蓝区','两只手一起把长件往返搬运一次']:
   a=w.brain.plan(v,None,control.scene(w.sim))
   print('PLAN',v,a,flush=True)
   assert a==(['back'] if v.startswith('把') else ['back','out'])
  passed=True;timer.stop();w.close()
 stage+=1
def run():
 try:check()
 except Exception:
  traceback.print_exc();timer.stop();w.close()
timer=QTimer();timer.timeout.connect(run);timer.start(300)
app.exec_();sys.exit(0 if passed else 1)
