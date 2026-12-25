from app import *
app=makeApp()
w=Window();w.showMaximized()
v=Voice();audio=(ROOT/'voice_test.pcm').read_bytes()
start=time.monotonic();transcript=v.recognize(audio);print('ASR',len(audio)/32000,time.monotonic()-start)
tasks=[transcript,'拿起蓝色罐子','把它放到右托盘','先把黄球放到右边，再把紫色瓶子放到左边']
i=0;paused=False;t=time.monotonic()
def snap(name):
 w.grab().scaledToWidth(1480,Qt.SmoothTransformation).save(name+'.jpg','JPG',91)
def check():
 global paused,i
 if time.monotonic()-t>115:
  print('Timeout',w.notice.text(),w.plan.toPlainText());w.close();return
 if w.task and not paused:
  w.pause();print('paused',w.paused);w.pause();paused=True
 if not w.send.isEnabled():
  if w.sim.failed:print('failed',w.plan.toPlainText());w.close()
  return
 if i==0:
  print('display',w.size(),w.view.size(),w.devicePixelRatioF());snap('arm')
 else:
  print('result',i,w.plan.toPlainText(),w.sim.held,w.sim.xyz('red'),w.sim.xyz('blue'),flush=True)
  print('TIMES',json.dumps(w.resultTimes))
  snap('run'+str(i))
 if i==len(tasks):
  timer.stop()
  assert w.sim.xyz('red')[0]<-.25 and w.sim.xyz('blue')[0]>.25
  assert w.sim.xyz('yellow')[0]>.25 and w.sim.xyz('purple')[0]<-.25
  w.reset();print('reset',w.sim.xyz('red'));w.close();return
 w.fill(tasks[i]);w.send.click();i+=1
timer=QTimer();timer.timeout.connect(check);timer.start(350)
sys.exit(app.exec_())
