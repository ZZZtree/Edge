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


class Window(QWidget):
 def __init__(self):
  super().__init__()
  self.setWindowTitle('EdgeHarness · RoboCasa365 × Marvin · 指令实验')
  self.setStyleSheet('QWidget{background:#10212d;color:#edf7fc;font:16px "Noto Sans CJK SC"} QPushButton,QComboBox{background:#254759;border-radius:6px;padding:10px} QPushButton:disabled{color:#7b939d} QPushButton:hover{background:#147c75} QPlainTextEdit{background:#162f3f;border:0;padding:8px}')
  self.setStyleSheet(self.styleSheet()+'QLineEdit{background:white;color:#142d40;font-size:19px;border:2px solid #24c3ad;border-radius:7px;padding:10px}')
  self.worker=Worker()
  v=QVBoxLayout(self)
  h=QHBoxLayout();v.addLayout(h)
  h.addWidget(QLabel('EdgeHarness    /    RoboCasa365    ×    Marvin 双灵巧手'),1)
  from PyQt5.QtCore import QProcess
  sorter=QPushButton('形状分拣')
  sorter.clicked.connect(lambda _: QProcess.startDetached(sys.executable,['-u',str(Path(__file__).with_name('shape_ui.py'))]))
  h.addWidget(sorter)
  self.mode=QComboBox();self.mode.addItems(['千问 + 规则校验','千问 · 分歧即停','仅规则执行']);h.addWidget(self.mode)
  c=QComboBox();c.addItems(['侧视 · 左','侧视 · 右','俯视']);h.addWidget(c)
  c.currentIndexChanged.connect(self.change)
  h=QHBoxLayout();v.addLayout(h)
  self.screen=QLabel('正在加载厨房与机械臂…');self.screen.setMinimumSize(640,432);self.screen.setAlignment(Qt.AlignCenter)
  h.addWidget(self.screen,3)
  self.notes=QPlainTextEdit();self.notes.setReadOnly(True);h.addWidget(self.notes,1)
  self.status=QLabel('加载中…');v.addWidget(self.status)
  v.addWidget(QLabel('独立工位自动切换   /   仿真滑台辅助   /   拉抽屉和冰箱门使用加装握把   /   点击示例填入指令'))
  h=QHBoxLayout();v.addLayout(h)
  self.controls=[self.mode]
  for t in examples:
   b=QPushButton(t);h.addWidget(b);b.clicked.connect(lambda _,x=t:self.prompt.setText(x));self.controls.append(b)
  h=QHBoxLayout();v.addLayout(h)
  h.addWidget(QLabel('输入指令'))
  self.prompt=QLineEdit();self.prompt.setPlaceholderText('例如：把纸盒搬到右侧');h.addWidget(self.prompt,1)
  self.go=QPushButton('发送并执行');self.go.setStyleSheet('background:#087669;color:white')
  self.go.clicked.connect(self.submit);self.prompt.returnPressed.connect(self.submit);h.addWidget(self.go)
  reset=QPushButton('重置工位');reset.clicked.connect(lambda:self.send('@reset'));h.addWidget(reset)
  self.controls.extend([self.prompt,self.go,reset])
  self.lock(True)
  self.worker.frame.connect(self.showFrame)
  self.worker.log.connect(self.notes.appendPlainText)
  self.worker.ready.connect(lambda:self.lock(False))
  self.worker.start()
 def showFrame(self,im,msg):
  self.screen.setPixmap(QPixmap.fromImage(im).scaled(self.screen.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
  self.status.setText(msg)
 def change(self,i):
  self.worker.view=i
  if not self.busy:self.send('@view')
 def lock(self,busy):
  self.busy=busy
  for b in self.controls:b.setEnabled(not busy)
 def submit(self):
  if self.prompt.text().strip() and not self.busy:self.send(self.prompt.text().strip())
 def send(self,op):
  self.lock(True);self.worker.q.put((op,self.mode.currentIndex()))
 def closeEvent(self,event):
  self.worker.requestInterruption();self.worker.q.put(None);self.worker.wait();event.accept()
app=QApplication(sys.argv)
w=Window();w.resize(1170,755);w.show()
if '--test' in sys.argv:
 from PyQt5.QtCore import QTimer
 cmds=iter(examples[:2])
 def check():
  if w.busy:QTimer.singleShot(300,check);return
  print(w.status.text(),w.notes.toPlainText().splitlines()[-1])
  t=next(cmds,None)
  if not t:
   print(w.notes.toPlainText());w.close();return
  w.prompt.setText(t);w.grab().save('/dev/shm/qt366.png');w.go.click();QTimer.singleShot(500,check)
 QTimer.singleShot(500,check)
sys.exit(app.exec_())

