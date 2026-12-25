from open_rig import *
from open_plan import plan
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
  self.cam.update_scene(self.k.d,camera=c,scene_option=opt)
  a=self.cam.render().copy()
  self.image.emit(QImage(a.data,960,540,2880,QImage.Format_RGB888).copy())
 def run(self):
  self.cam=None
  while True:
   item=self.q.get()
   if item is None:break
   cmd,seed,goal=item
   try:
    if cmd=='reset':
     if self.cam:self.cam.close();self.cam=None
     self.k=k=OpenStation(seed);self.placed=[]
     self.cam=mj.Renderer(k.m,height=540,width=960)
     self.draw()
     self.note.emit('工位 '+str(seed)+' 已就绪')
     self.ready.emit('plan')
    elif cmd=='plan':
     raw,ms=plan(goal,k.parts,k.slots, self.placed or None)
     self.note.emit('千问计划编号  '+raw+'   '+str(ms)+' ms')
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
      pairs,(count,total)=k.move(i,j,self.draw)
      ok,off=k.stable(i,j)
      self.note.emit(f'抬升后双手指接触采样 {count}/{total}  偏移 mm {np.round(off*1000,1)}')
      if not ok or count==0:raise RuntimeError('接触或落位复核失败，请重置')
      self.note.emit(f'稳定采样 {sum(k.samples)}/100  漂移 {k.drift*1000:.2f} mm')
      self.placed=[v for v in self.placed if not v.startswith(k.parts[i]+'→')]
      self.placed.append(k.parts[i]+'→'+targets['ABCD12345678'.index(j)])
      self.note.emit('物理复核通过，请核对是否符合指令')
      if cmd=='step':break
     self.ready.emit('next' if self.todo else 'plan')
   except InterruptedError:break
   except Exception as e:
    traceback.print_exc();self.note.emit(str(e));self.ready.emit('plan' if cmd=='plan' else 'end')
  if self.cam:self.cam.close()
class UI(QWidget):
 def __init__(self):
  super().__init__()
  self.setWindowTitle('EdgeHarness · Marvin 开放目标实验')
  self.setStyleSheet('QWidget{background:#112431;color:#edf7fa;font:16px "Noto Sans CJK SC"} QPushButton{background:#126e70;padding:9px;border-radius:5px} QPushButton:disabled{background:#273e49;color:#799099} QLineEdit,QPlainTextEdit{background:#0c1b26;padding:6px}')
  v=QVBoxLayout(self)
  self.info=QLabel();v.addWidget(self.info)
  h=QHBoxLayout();v.addLayout(h)
  self.pic=QLabel('加载仿真中…');self.pic.setFixedSize(800,450);h.addWidget(self.pic)
  self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMinimumWidth(290);h.addWidget(self.log)
  v.addWidget(QLabel('左侧物体 A–D   /   右侧槽位 1–4   ·   千问读取形状清单，双手直接接触物体。请先核对计划再执行。'))
  self.goal=QLineEdit('把三角形块堆叠到圆形块上面');v.addWidget(self.goal)
  bar=QHBoxLayout();v.addLayout(bar);self.buttons={}
  for key,title in [('reset','重置'),('shuffle','随机布局'),('plan','千问规划'),('step','执行一件'),('all','连续执行')]:
   b=QPushButton(title);bar.addWidget(b);self.buttons[key]=b;b.clicked.connect(lambda _,x=key:self.send(x))
  self.goal.textChanged.connect(lambda:self.unlock('plan'))
  self.w=Worker();self.w.note.connect(self.log.appendPlainText);self.w.ready.connect(self.unlock)
  self.w.image.connect(lambda im:self.pic.setPixmap(QPixmap.fromImage(im).scaled(800,450,Qt.KeepAspectRatio,Qt.SmoothTransformation)))
  self.w.start();self.seed=8;self.send('reset')
 def unlock(self,state):
  self.goal.setEnabled(state in ('plan','run'))
  for key,b in self.buttons.items():b.setEnabled(state!='busy' and (key in ('reset','shuffle') or (key=='plan' and state in ('plan','run')) or (key in ('all','step') and state in ('run','next'))))
 def send(self,key):
  if key=='shuffle':self.seed=random.randrange(100000);key='reset'
  if key=='reset':
   a,b=layout(self.seed)
   self.info.setText('  '.join(x+' '+s for x,s in zip('ABCD',a))+'      |      '+'  '.join(x+' '+s for x,s in zip('1234',b)))
  self.unlock('busy');self.w.q.put((key,self.seed,self.goal.text()))
 def closeEvent(self,e):
  self.w.requestInterruption();self.w.q.put(None);self.w.wait();e.accept()
app=QApplication(sys.argv)
ui=UI();ui.show()
sys.exit(app.exec_())

