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
 state=list(getattr(w,'expected',w.placed))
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
    w.cache[(goal.strip(),tuple(state))]=(result,ms)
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
  self.q=queue.Queue();self.cache={};self.expected=[]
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
 def run(self):
  self.cam=None
  self.note.emit('正在初始化共享池，首次请求时加载模型…')
  self.rt=Managed()
  while True:
   item=self.q.get()
   if item is None:break
   cmd,seed,goal,mode,drafts=item
   try:
    if cmd=='reset':
     if self.cam:self.cam.close();self.cam=None
     self.k=k=OpenStation(seed);self.placed=[];self.expected=[];self.cache.clear()
     self.rt.reset(mode)
     k.step=self.rt.native(k)
     if mode:
      names=[k.m.body(int(b)).name for b in k.m.geom_bodyid]
      mask=np.array([s.startswith(('l_','r_')) for s in names])
      def fast():
       g=k.d.contact.geom
       return {(names[a],names[b]) for a,b in g[mask[g].any(axis=1)]}
      k.touch=fast
     self.cam=mj.Renderer(k.m,height=540,width=800)
     self.draw()
     self.note.emit('工位 '+str(seed)+' 已就绪')
     self.ready.emit('plan')
    elif cmd=='plan':
     key=(goal.strip(),tuple(self.placed))
     item=self.cache.pop(key,None)
     if item:
      raw,ms=item
      self.note.emit(f'命中已复核的草案 · 原计算 {ms:.0f} ms · 无需重新调用')
      ms=0
     else:
      with load_jobs(self,''):raw,ms=self.rt.plan(goal,k.parts,k.slots, self.placed or None)
     self.note.emit('千问计划编号  '+raw+('   缓存命中' if item else '   '+str(ms)+' ms'))
     m=self.rt.metrics[-1]
     if not item:self.note.emit(f"首 token {m['ttft']:.0f} ms · 分块 {m['blocks']:.0f} · 复用 {m['saved']:.0f} token")
     if raw=='STOP':self.ready.emit('plan');continue
     self.todo=[('ABCD'.index(t[0]),t[1]) for t in raw.split(',')]
     targets=[s+'顶面' for s in k.parts]+[s+'槽' for s in k.slots]+[s+'原位' for s in k.parts]
     for i,j in self.todo:self.note.emit('ABCD'[i]+' '+k.parts[i]+' → '+targets['ABCD12345678'.index(j)])
     if any(j=='ABCD'[i] for i,j in self.todo):
      self.note.emit('计划含自身作为支撑物，请重新规划')
      self.ready.emit('plan');continue
     self.ready.emit('run')
    else:
     while self.todo:
      i,j=self.todo.pop(0)
      self.note.emit('直接抓取 '+'ABCD'[i]+' → '+j)
      self.cache.clear()
      self.expected=[v for v in self.placed if not v.startswith(k.parts[i]+'→')]+[k.parts[i]+'→'+targets['ABCD12345678'.index(j)]]
      before=[k.pos(u).copy() for u in range(4)]
      with load_jobs(self,drafts if not self.todo else ''):pairs,(count,total)=k.move(i,j,self.draw)
      if any(np.linalg.norm(k.pos(u)-before[u])>.01 for u in range(4) if u!=i):
       self.cache.clear();self.note.emit('其他物体发生位移，草案作废')
      st=self.rt.stats()
      self.note.emit(f"工位累计 · 完成 {st['completed']:.0f} · 许可归还 {st['returned']:.0f} · 视觉 {len(self.rt.frames)} 帧 · 控制 P99 {np.percentile(self.rt.controls,99):.2f} ms")
      d=self.rt.details();sample=self.rt.sample(d['ns'])
      self.note.emit(f"传感器累计 {d['samples']} · 末次接触数 {int(sample[1]) if sample else '—'} · 上下文 {d['context']}")
      ok,off=k.stable(i,j)
      self.note.emit(f'抬升后双手指接触采样 {count}/{total}  偏移 mm {np.round(off*1000,1)}')
      if not ok or not k.verify(i,j)[0] or count==0:raise RuntimeError('接触或落位复核失败，请重置')
      self.note.emit(f'稳定采样 {sum(k.samples)}/100  漂移 {k.drift*1000:.2f} mm')
      self.placed=[v for v in self.placed if not v.startswith(k.parts[i]+'→')]
      self.placed.append(k.parts[i]+'→'+targets['ABCD12345678'.index(j)])
      self.note.emit('物理复核通过，请核对是否符合指令')
      if cmd=='step':break
     self.ready.emit('next' if self.todo else 'plan')
   except InterruptedError:break
   except Exception as e:
    self.cache.clear();traceback.print_exc();self.note.emit(str(e));self.ready.emit('plan' if cmd=='plan' else 'end')
  if self.cam:self.cam.close()
  self.rt.close()
class UI(QWidget):
 def __init__(self):
  super().__init__()
  self.setWindowTitle('EdgeHarness · Marvin 多模型资源管理')
  self.setStyleSheet('QWidget{background:#112431;color:#edf7fa;font:16px "Noto Sans CJK SC"} QPushButton{background:#126e70;padding:9px;border-radius:5px} QPushButton:disabled{background:#273e49;color:#799099} QLineEdit,QPlainTextEdit{background:#0c1b26;padding:6px}')
  v=QVBoxLayout(self)
  self.info=QLabel();v.addWidget(self.info)
  self.resources=QLabel('准备双相机与传感器…');v.addWidget(self.resources)
  self.poll=QTimer(self);self.poll.timeout.connect(self.refresh);self.poll.start(1000)
  h=QHBoxLayout();v.addLayout(h)
  self.pic=QLabel('加载仿真中…');self.pic.setFixedSize(800,450);h.addWidget(self.pic)
  self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMinimumWidth(290);h.addWidget(self.log)
  v.addWidget(QLabel('左侧物体 A–D   /   右侧槽位 1–4   ·   千问读取形状清单，双手直接接触物体。请先核对计划再执行。'))
  self.goal=QLineEdit('把三角形块堆叠到圆形块上面');v.addWidget(self.goal)
  self.drafts=QLineEdit();self.drafts.setPlaceholderText('后续指令用；分隔，末段动作中预计算。完成后点击「取下一条」核对计划。');v.addWidget(self.drafts)
  self.mode=QComboBox();self.mode.addItems(['直连 · 整段推理','Runtime · 64 token 无缓存','Runtime · 自适应分块 + KV 复用','Runtime · 整段无缓存']);self.mode.setCurrentIndex(2);v.addWidget(self.mode)
  self.mode.currentIndexChanged.connect(lambda _:self.send('reset'))
  bar=QHBoxLayout();v.addLayout(bar);self.buttons={}
  for key,title in [('reset','重置'),('shuffle','随机布局'),('plan','千问规划'),('step','执行一件'),('all','连续执行')]:
   b=QPushButton(title);bar.addWidget(b);self.buttons[key]=b;b.clicked.connect(lambda _,x=key:self.send(x))
  nxt=QPushButton('取下一条');bar.addWidget(nxt);self.buttons['draft']=nxt
  def consume():
   seq=[g.strip() for g in self.drafts.text().replace(';','；').split('；') if g.strip()]
   if not seq:self.log.appendPlainText('请先输入后续指令');return
   self.goal.setText(seq.pop(0));self.drafts.setText('；'.join(seq));self.send('plan')
  nxt.clicked.connect(consume)
  self.goal.textChanged.connect(lambda:self.unlock('plan'))
  self.w=Worker();self.w.note.connect(self.log.appendPlainText);self.w.ready.connect(self.unlock)
  self.w.image.connect(lambda im:self.pic.setPixmap(QPixmap.fromImage(im).scaled(800,450,Qt.KeepAspectRatio,Qt.SmoothTransformation)))
  self.w.start();self.seed=8;self.send('reset')
 def refresh(self):
  x=getattr(self.w,'rt',None)
  if not x or x.closed or not x.guard.acquire(False):return
  try:
   # Read only cached telemetry on the UI thread.
   free=x.history[-1][-1] if x.history else '—'
   a,b=['在线' if v else '待机' for v in x.loaded]
   self.resources.setText(f'千问 {a}   ·   YOLOX {b}   ·   可准入余量 {free} MiB   ·   KV 上限 {x.budget} tokens   ·   双视角 {x.seq[0]} / {x.seq[1]}   ·   拒绝 {x.events["refused"]}')
  finally:x.guard.release()
 def unlock(self,state):
  self.stage=state;self.mode.setEnabled(state!='busy');self.drafts.setEnabled(state!='busy')
  self.goal.setEnabled(state in ('plan','run'))
  for key,b in self.buttons.items():b.setEnabled(state!='busy' and ((key=='draft' and state=='plan') or key in ('reset','shuffle') or (key=='plan' and state in ('plan','run')) or (key in ('all','step') and state in ('run','next'))))
 def send(self,key):
  if key=='shuffle':self.seed=random.randrange(100000);key='reset'
  if key=='reset':
   a,b=layout(self.seed)
   self.info.setText('  '.join(x+' '+s for x,s in zip('ABCD',a))+'      |      '+'  '.join(x+' '+s for x,s in zip('1234',b)))
  self.unlock('busy');self.w.q.put((key,self.seed,self.goal.text(),self.mode.currentIndex(),self.drafts.text().replace(';','；')))
 def closeEvent(self,e):
  self.w.requestInterruption();self.w.q.put(None);self.w.wait();e.accept()
