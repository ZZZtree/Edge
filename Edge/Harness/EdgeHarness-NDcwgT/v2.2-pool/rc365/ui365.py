from demo365 import *
from PyQt5.QtCore import QThread,Qt,pyqtSignal
from PyQt5.QtGui import QImage,QPixmap
from PyQt5.QtWidgets import QApplication,QWidget,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QPlainTextEdit,QComboBox
import queue,traceback
class Worker(QThread):
 frame=pyqtSignal(object,str)
 log=pyqtSignal(str)
 ready=pyqtSignal()
 def __init__(self):
  super().__init__()
  self.q=queue.Queue()
  self.view=0
 def run(self):
  try:
   k=Kitchen()
   with mj.Renderer(k.m,540,800) as renderer:
    def draw():
     im=np.ascontiguousarray(k.render(renderer,self.view))
     self.frame.emit(QImage(im.data,800,540,2400,QImage.Format_RGB888).copy(),f'抽屉开度  {k.opening()*100:.2f}%     滑台  {k.d.joint("rail").qpos[0]*1000:.0f} mm     接触对  {len(k.touch())}')
    self.log.emit('已加载 Marvin 021Pro · 56 执行器 / 540 传感器')
    draw();self.ready.emit()
    while True:
     op=self.q.get()
     if op=='exit':return
     try:
      if op=='reset':k.reset()
      elif op!='view':run(k,renderer,draw,self.log.emit,op,self.isInterruptionRequested)
      draw()
     except InterruptedError:return
     except Exception as exc:self.log.emit('执行中止 '+str(exc));traceback.print_exc()
     self.ready.emit()
  except Exception as exc:self.log.emit(str(exc));traceback.print_exc()
class Window(QWidget):
 def __init__(self):
  super().__init__()
  self.setWindowTitle('EdgeHarness · RoboCasa365 × Marvin')
  self.setStyleSheet('QWidget{background:#10212d;color:#edf7fc;font:16px "Noto Sans CJK SC"} QPushButton,QComboBox{background:#254759;border-radius:6px;padding:10px} QPushButton:disabled{color:#7b939d} QPushButton:hover{background:#147c75} QPlainTextEdit{background:#162f3f;border:0;padding:8px}')
  self.worker=Worker()
  v=QVBoxLayout(self)
  h=QHBoxLayout();v.addLayout(h)
  h.addWidget(QLabel('EdgeHarness    /    RoboCasa365    ×    Marvin 双灵巧手'),1)
  c=QComboBox();c.addItems(['侧视 · 左','侧视 · 右','俯视']);h.addWidget(c)
  c.currentIndexChanged.connect(self.change)
  h=QHBoxLayout();v.addLayout(h)
  self.screen=QLabel('正在加载厨房与机械臂…');self.screen.setMinimumSize(640,432);self.screen.setAlignment(Qt.AlignCenter)
  h.addWidget(self.screen,3)
  self.notes=QPlainTextEdit();self.notes.setReadOnly(True);h.addWidget(self.notes,1)
  self.status=QLabel('固定布局 01 · CloseDrawer · 仿真');v.addWidget(self.status)
  v.addWidget(QLabel('仿真滑台推进，双手接触抽屉面板。千问模式只接受“推回”，达标后禁止重复执行。'))
  h=QHBoxLayout();v.addLayout(h)
  self.controls=[]
  for name,op in [('重置现场','reset'),('左右手屈指测试','hands'),('滑台辅助关抽屉','push'),('千问判决并执行','qwen')]:
   b=QPushButton(name);h.addWidget(b);b.clicked.connect(lambda _,x=op:self.send(x));self.controls.append(b)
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
  if not self.busy:self.send('view')
 def lock(self,busy):
  self.busy=busy
  for b in self.controls:b.setEnabled(not busy)
 def send(self,op):
  self.lock(True);self.worker.q.put(op)
 def closeEvent(self,event):
  self.worker.requestInterruption();self.worker.q.put('exit');self.worker.wait();event.accept()
app=QApplication(sys.argv)
w=Window();w.resize(1170,755);w.show();sys.exit(app.exec_())

