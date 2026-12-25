from actions import *
from intent import choose,ops
from PyQt5.QtCore import QThread,Qt,pyqtSignal
from PyQt5.QtGui import QImage,QPixmap
from PyQt5.QtWidgets import QApplication,QWidget,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QPlainTextEdit,QComboBox,QLineEdit
import queue,traceback,re
examples=['捡起橙色纸盒并保持','把纸盒搬到右侧','拉开抽屉','打开冰箱门','把抽屉推回去']
def parse(t):
 if re.search('不要|别|禁止|取消|然后|再把|向左|左边|左侧|取出|拿出|里面|放入|放进',t):return 5
 yes=lambda x:bool(re.search(x,t))
 if sum(map(yes,['抽屉','冰箱','盒|箱子|包裹']))>1:return 5
 if yes('抽屉'):
  if yes('关|推回|合上'):return 4
  if yes('拉|开'):return 2
 if yes('冰箱') and yes('开|拉') and not yes('关'):return 3
 if yes('纸盒|箱子|盒子|包裹'):
  if yes('搬|右|转移|运送|移动'):return 1
  if yes('拿|举|捡|拾|提|抓|抬'):return 0
 return 5
class Worker(QThread):
 frame=pyqtSignal(object,str)
 log=pyqtSignal(str)
 ready=pyqtSignal()
 def __init__(self):
  super().__init__();self.q=queue.Queue();self.view=0;self.renderer=None;self.k=None;self.phase='init'
 def draw(self):
  k=self.k
  im=np.ascontiguousarray(k.render(self.renderer,self.view))
  x=measure(k)
  val=f'纸盒高度 {x[2]*100:.1f} cm   横移 {(x[0]-3.1)*100:.1f} cm' if k.task=='box' else (f'冰箱门 {x[0]:.1f}°' if k.task=='fridge' else f'抽屉开度 {x[0]:.1f}%')
  self.frame.emit(QImage(im.data,640,432,1920,QImage.Format_RGB888).copy(),val+f'     机械臂接触对 {len(k.touch())}')
 def load(self,task):
  self.log.emit('加载独立工位 · '+dict(box='纸盒搬运',fridge='冰箱门 · 辅助握把',drawer='拉抽屉 · 辅助握把',push='关抽屉')[task])
  if self.k and self.k.task==task:self.k.reset()
  else:
   k=Kitchen(task)
   if self.renderer:self.renderer.close()
   self.renderer=mj.Renderer(k.m,432,640);self.k=k
  self.phase='init';self.draw()
 def execute(self,text,mode):
  if text=='@view':self.draw();return
  if text=='@reset':self.load(self.k.task if self.k else 'box');return
  self.log.emit('指令   '+text)
  n=parse(text)
  if mode!=2:
   try:
    raw,ms=choose(text)
    self.log.emit(f'千问原始选择   {raw} · {ms} ms')
    if raw!=ops[n]:
     if mode==1:self.log.emit('与指令不一致，停止执行');return
     self.log.emit('Harness 规则纠正 → '+ops[n])
   except Exception as exc:
    self.log.emit('千问服务不可用，可切换仅规则模式。'+str(exc));return
  if n==5:self.log.emit('请使用上方示例，一次输入一个支持的动作。');return
  task=['box','box','drawer','fridge','push'][n]
  if self.phase=='held' and task!='box':self.log.emit('手中有纸盒，请先搬运放下或重置。');return
  if self.k.task!=task:self.load(task)
  if self.phase in ('done','fault') or (self.phase=='held' and n==0):
   self.log.emit('已执行或需复核。如要重试请重置本工位。');return
  part='pick' if n==0 else 'place' if self.phase=='held' else 'full'
  self.phase='fault'
  self.log.emit('执行   '+ops[n])
  both,peak=action(self.k,self.log.emit,self.draw,self.isInterruptionRequested,part)
  x=measure(self.k)
  released=not self.k.touch()
  ok=[peak>.18 and x[-1]>1.16 and not released,abs(x[0]-3.43)<.03 and abs(x[-1]-.985)<.01 and released,x[0]>=95 and released,x[0]>=30 and released,x[0]<=5 and released][n] and both>0
  self.phase=('held' if n==0 else 'done') if ok else 'fault'
  self.log.emit(('通过物理复核' if ok else '未通过复核')+(' · 仿真停在举起姿态，可继续搬运' if self.phase=='held' else ''))
 def run(self):
  try:
   self.load('box');self.ready.emit()
   while True:
    cmd=self.q.get()
    if cmd is None:return
    try:self.execute(*cmd)
    except InterruptedError:return
    except Exception as exc:traceback.print_exc();self.log.emit(str(exc))
    self.ready.emit()
  finally:
   if self.renderer:self.renderer.close()

