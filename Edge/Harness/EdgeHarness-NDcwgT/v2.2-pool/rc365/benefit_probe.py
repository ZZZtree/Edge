from open_rig import *
from managed import Managed,AdmissionError
from PyQt5.QtCore import QTimer
import threading,time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
@contextmanager
def load_jobs(w,drafts):
 end=threading.Event()
 k=w.k
 state=list(w.placed)
 def camera():
  due=time.monotonic()
  seen=[-1,-1]
  while not end.is_set():
   for i in (0,1):
    if seen[i]==w.rt.seq[i]:continue
    try:
     _,stamp=w.rt.detect(i);seen[i]=stamp[0]
    except AdmissionError as e:
     w.note.emit(str(e));return
   due=max(due+.04,time.monotonic())
   end.wait(max(0,due-time.monotonic()))
 def ahead():
  for goal in drafts.split('；'):
   if goal.strip() and not w.isInterruptionRequested():
    try:result,ms=w.rt.plan(goal,k.parts,k.slots,state or None)
    except AdmissionError as e:
     w.note.emit('暂停预规划 '+str(e));return
    w.note.emit(f'后续草案（未执行） {goal} → {result}  {ms} ms')
 with ThreadPoolExecutor(2) as pool:
  v=pool.submit(camera);p=pool.submit(ahead)
  try:yield
  finally:
   end.set();v.result();p.result()

from PyQt5.QtCore import Qt,QThread,pyqtSignal
from PyQt5.QtGui import QImage,QPixmap
from PyQt5.QtWidgets import *
import sys,queue,traceback
class Worker(QThread):
 image=pyqtSignal(QImage)
 note=pyqtSignal(str)
 ready=pyqtSignal(str)
 def __init__(self):
  super().__init__()
  self.q=queue.Queue()
 def draw(self):
  if self.isInterruptionRequested():raise InterruptedError()
  c=mj.MjvCamera();mj.mjv_defaultCamera(c)
  c.lookat[:]=[-4,-.05,1.05]
  c.distance=3.0;c.elevation=-49;c.azimuth=90
  opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
  for i in (0,1):
   c.azimuth=(90,115)[i]
   self.cam.update_scene(self.k.d,camera=c,scene_option=opt)
   self.rt.publish(i,lambda out:self.cam.render(out=out))
  with self.rt.read(0) as (_,a,_):
   self.image.emit(QImage(a.data,800,540,2400,QImage.Format_RGB888).copy())
import json
clock=time.perf_counter
goals=['把三角形块堆叠到圆形块上面','把正方形放在长方形上面']
w=Worker();x=w.rt=Managed();w.placed=[]
def trial(mode):
 k=w.k=OpenStation(8)
 x.reset(2);k.step=x.native(k)
 names=[k.m.body(int(b)).name for b in k.m.geom_bodyid]
 mask=np.array([s.startswith(('l_','r_')) for s in names])
 def fast():
  g=k.d.contact.geom
  return {(names[a],names[b]) for a,b in g[mask[g].any(axis=1)]}
 k.touch=fast
 with mj.Renderer(k.m,height=540,width=800) as cam:
  w.cam=cam;w.draw()
  x.detect(0);x.detect(1)
  x.plan(goals[0],k.parts,k.slots)
  start=clock()
  raw,_=x.plan(goals[0],k.parts,k.slots)
  assert raw=='CB',(raw,k.parts)
  t1=clock()
  pos=[k.pos(j).copy() for j in (0,3)]
  def future():
   a=x.plan(goals[1],k.parts,k.slots,['三角形→圆形顶面'])
   return a,clock()-t1
  with ThreadPoolExecutor(1) as ex:
   with load_jobs(w,''):
    f=ex.submit(future) if mode else None
    k.move(2,'B',w.draw)
   assert k.stable(2,'B')[0]
   t2=clock()
   assert all(np.linalg.norm(k.pos(j)-p)<.01 for j,p in zip((0,3),pos))
   (raw,ms),finished=f.result() if f else future()
   assert raw=='AD',raw
   t3=clock()
   print('switch',mode,t2-t1,t3-t2,ms,flush=True)
   with load_jobs(w,''):k.move(0,'D',w.draw)
   success=[k.stable(0,'D')[0],k.stable(2,'B')[0]]
  end=clock()
  row=dict(ahead=mode,ok=success,first=t1-start,move1=t2-t1,gap=t3-t2,move2=end-t3,wall=end-start,model2=ms,ready=finished,p99=np.percentile(x.controls,99),frames=len(x.frames))
  print('RESULT',row,flush=True)
  with open('/dev/shm/benefit.jsonl','a') as fp:print(json.dumps(row),file=fp)
try:
 for mode in [0,1]:trial(mode)
finally:x.close()
