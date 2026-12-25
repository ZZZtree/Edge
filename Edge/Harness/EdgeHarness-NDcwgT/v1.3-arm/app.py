import os,sys,threading,time,html,traceback,math,json
BOOT=time.monotonic()
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'deps'))
os.environ.setdefault('MUJOCO_GL','egl')
from PyQt5.QtWidgets import (QApplication,QWidget,QLabel,QPushButton,QFrame,QHBoxLayout,QVBoxLayout,
    QPlainTextEdit,QTextBrowser,QSizePolicy,QShortcut)
from PyQt5.QtCore import Qt,pyqtSignal,QTimer,QProcess,QIODevice,QLockFile,QSize
from PyQt5.QtGui import QImage,QPixmap,QIcon,QKeySequence,QPainter,QColor,QPen
from sim import Simulation,mj,np,ITEMS
import control
from brain import Brain,Voice

def box(target=None,vertical=False,gap=10,pad=0):
 l=QVBoxLayout(target) if vertical else QHBoxLayout(target)
 l.setContentsMargins(*([pad]*4 if isinstance(pad,int) else pad));l.setSpacing(gap)
 return l
def frame(name='card'):
 w=QFrame();w.setObjectName(name);return w
def txt(text,name='',wrap=False):
 w=QLabel(text);w.setObjectName(name);w.setTextFormat(Qt.PlainText);w.setWordWrap(wrap)
 return w
def button(title,fn,name=''):
 w=QPushButton(title);w.setObjectName(name);w.setCursor(Qt.PointingHandCursor);w.clicked.connect(fn);return w
def style(w,name):
 w.setObjectName(name);w.style().unpolish(w);w.style().polish(w)
def line(layout):
 f=frame('rule');f.setFixedHeight(1);layout.addWidget(f)

class Input(QPlainTextEdit):
 enter=pyqtSignal()
 def keyPressEvent(self,e):
  if e.key() in (Qt.Key_Return,Qt.Key_Enter) and not e.modifiers()&Qt.ShiftModifier:
   self.enter.emit();return
  super().keyPressEvent(e)

class View(QWidget):
 def __init__(self,sim):
  super().__init__();self.sim=sim;self.renderer=None;self.image=None;self.last=None
  self.setMinimumSize(420,320);self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
  self.setCursor(Qt.OpenHandCursor)
  self.cam=mj.MjvCamera();mj.mjv_defaultCamera(self.cam)
  self.reset()
 def reset(self,top=False):
  self.cam.lookat[:]=[0,.012,.184 if not top else .05]
  self.cam.azimuth=116 if not top else 90
  self.cam.elevation=-31 if not top else -82
  self.distance=1.52 if not top else 1.36
  if self.renderer:self.renderFrame()
 def renderFrame(self):
  w=max(1,self.width());h=max(1,self.height());aspect=w/h
  rw=min(1280,max(704,int(w/64)*64));rh=min(1008,max(320,int(rw/aspect/8)*8))
  rw=min(1440,int(rh*aspect/8)*8)
  if not self.renderer or self.dims!=(rw,rh):
   if self.renderer:self.renderer.close()
   self.renderer=mj.Renderer(self.sim.m,height=rh,width=rw);self.dims=(rw,rh)
  self.cam.distance=self.distance*max(1.,1.42/aspect)
  self.renderer.update_scene(self.sim.d,camera=self.cam)
  rgb=np.ascontiguousarray(self.renderer.render())
  self.image=QImage(rgb.data,rw,rh,rw*3,QImage.Format_RGB888).copy()
  self.update()
 def paintEvent(self,event):
  p=QPainter(self);p.setRenderHint(QPainter.SmoothPixmapTransform)
  if self.image:p.drawImage(self.rect(),self.image)
  else:p.fillRect(self.rect(),QColor('#bcc8d6'))
  p.end()
 def resizeEvent(self,event):
  if not hasattr(self,'resizeTimer'):
   self.resizeTimer=QTimer(self);self.resizeTimer.setSingleShot(True);self.resizeTimer.timeout.connect(self.renderFrame)
  self.resizeTimer.start(170)
 def mousePressEvent(self,e):
  self.last=e.pos();self.setCursor(Qt.ClosedHandCursor)
 def mouseMoveEvent(self,e):
  if self.last is None:return
  d=e.pos()-self.last;self.last=e.pos()
  self.cam.azimuth-=d.x()*.37;self.cam.elevation=np.clip(self.cam.elevation-d.y()*.32,-89,-6);self.renderFrame()
 def mouseReleaseEvent(self,e):self.last=None;self.setCursor(Qt.OpenHandCursor)
 def mouseDoubleClickEvent(self,e):self.reset()
 def wheelEvent(self,e):
  self.distance=np.clip(self.distance*math.exp(-e.angleDelta().y()*.001),.6,2.6);self.renderFrame()

class Window(QWidget):
 eventReady=pyqtSignal(str,object)
 def __init__(self):
  super().__init__()
  self.setObjectName('main');self.setWindowTitle('EdgeHarness  ·  灵巧手工作台')
  self.setWindowIcon(QIcon(str(ROOT/'logo.svg')))
  self.setStyleSheet((ROOT/'ui.qss').read_text())
  self.sim=Simulation();self.brain=Brain();self.voice=None
  self.started=None;self.loadSeconds=None;self.resultTimes={};self.speechTimes=None;self.closing=False;self.serial=0;self.busy=False;self.task=None;self.paused=False
  self.recording=False;self.audio=bytearray();self.rec=None
  self.eventReady.connect(self.receive)
  self.resize(1440,880)
  root=box(self,True,0)
  head=frame('top');head.setFixedHeight(68);root.addWidget(head)
  row=box(head,pad=(24,0,24,0),gap=13)
  logo=QLabel();logo.setPixmap(self.windowIcon().pixmap(36,36));row.addWidget(logo)
  row.addWidget(txt('EdgeHarness','brand'));row.addWidget(txt('灵巧手工作台','h'));row.addStretch()
  self.model=txt('Qwen 3.5 · 9B    加载中','tag');self.model.setFixedHeight(34);row.addWidget(self.model);row.addWidget(txt('Jetson AGX Orin','muted'))
  body=box(gap=18,pad=20);root.addLayout(body,1)
  left=frame();body.addWidget(left,1)
  layout=box(left,True,0,1);bar=box(gap=9,pad=(17,12,17,12));layout.addLayout(bar)
  bar.addWidget(txt('桌面仿真','h'));bar.addWidget(txt('MuJoCo','tag'));bar.addStretch()
  self.view=View(self.sim)
  bar.addWidget(button('俯视',lambda:self.view.reset(True)))
  bar.addWidget(button('默认视角',lambda:self.view.reset()))
  bar.addWidget(button('重置场景',self.reset))
  layout.addWidget(self.view,1)
  strip=box(pad=(17,10,17,9));layout.addLayout(strip)
  strip.addWidget(txt('拖动旋转   ·   滚轮缩放   ·   双击复位','small'));strip.addStretch()
  for label,color in [('左托盘','#365beb'),('右托盘','#048778')]:
   tag=txt('■  '+label,'muted');tag.setStyleSheet('color:'+color);strip.addWidget(tag)
  line(layout)
  row=box(gap=16,pad=(18,13,18,16));layout.addLayout(row)
  self.stats=[]
  for h in ['当前动作','手中物体','接触手指','物体提升']:
   col=box(vertical=True,gap=3);row.addLayout(col,1);col.addWidget(txt(h,'muted'))
   v=txt('—','value');col.addWidget(v);self.stats.append(v)
  self.pauseBtn=button('暂停',self.pause,'stop');row.addWidget(self.pauseBtn)
  right=frame();right.setFixedWidth(386);body.addWidget(right)
  panel=box(right,True,11,19)
  row=box();panel.addLayout(row);row.addWidget(txt('自然语言控制','h'));row.addStretch()
  self.ready=txt('准备中','tag');row.addWidget(self.ready)
  self.text=Input();self.text.setPlaceholderText('例如，把红色方块放到左托盘');self.text.setFixedHeight(91);panel.addWidget(self.text);self.text.enter.connect(self.submit)
  row=box();panel.addLayout(row)
  self.mic=button('语音输入',self.record);self.mic.setMinimumHeight(42);row.addWidget(self.mic,2)
  self.send=button('发送并执行',self.submit,'go');self.send.setMinimumHeight(42);row.addWidget(self.send,3)
  self.notice=txt('Enter 发送，Shift + Enter 换行','small',True);panel.addWidget(self.notice)
  panel.addSpacing(4);panel.addWidget(txt('示例指令   ·   点击填入','muted'))
  self.examples=[]
  for phrase in ['把红色方块放到左托盘','拿起蓝色罐子','先把黄球放到右边，再把紫色瓶子放到左边']:
   w=button(phrase,lambda _,s=phrase:self.fill(s),'example');self.examples.append(w);panel.addWidget(w)
  panel.addSpacing(4);line(panel)
  row=box();panel.addLayout(row);row.addWidget(txt('动作计划','h'));row.addStretch()
  self.ms=txt('','muted');row.addWidget(self.ms)
  self.plan=QTextBrowser();self.plan.setMinimumHeight(115);self.plan.setFocusPolicy(Qt.NoFocus);panel.addWidget(self.plan,1)
  self.plan.setHtml('<span style="color:#6e7e96">输入指令后，这里会显示 Qwen 生成的动作和执行进度。</span>')
  self.timing=txt('耗时从发送指令开始，直到机械臂完成动作。','muted',True);self.timing.setMinimumHeight(46);panel.addWidget(self.timing)
  self.watch=QTimer(self);self.watch.timeout.connect(self.elapsed);self.watch.start(100)
  foot=frame('foot');panel.addWidget(foot);f=box(foot,True,6,12)
  f.addWidget(txt('场景物品','bold'));f.addWidget(txt('红色方块　蓝色罐子　黄色小球\n绿色长方体　紫色瓶子','muted'))
  self.act='待机';self.updateStats();self.updateButtons();self.text.setFocus()
  self.clock=QTimer(self);self.clock.timeout.connect(self.advance);self.clock.setInterval(25);self.clock.setTimerType(Qt.PreciseTimer)
  self.short=QShortcut(QKeySequence('Escape'),self);self.short.activated.connect(self.pause)
  QTimer.singleShot(100,self.start)
 def elapsed(self):
  if self.started is None:return
  wall=time.monotonic()-self.started
  self.ms.setText(f'已用 {wall:.1f} s')
  if self.task:
   self.timing.setText(f'模型规划 {self.planSeconds:.2f} s     动作执行 {time.monotonic()-self.execStart:.2f} s'+('（含暂停）' if self.paused else ''))
  else:self.timing.setText('正在等待 Qwen 生成动作计划…')
 def finishTiming(self):
  now=time.monotonic()
  wall=now-self.started
  execwall=now-self.execStart
  simtime=self.sim.d.time-self.simStart
  self.started=None
  self.ms.setText(f'总计 {wall:.2f} s')
  self.timing.setText(f'模型规划 {self.planSeconds:.2f} s     动作执行 {execwall:.2f} s'+chr(10)+f'仿真时间 {simtime:.2f} s    生成 {self.brain.last["usage"].get("completion_tokens","—")} tokens')
  self.resultTimes=dict(startup_s=self.loadSeconds,model_s=self.planSeconds,execution_s=execwall,send_to_done_s=wall,physics_s=simtime,**self.brain.last)
 def worker(self,kind,fn):
  token=self.serial
  def background():
   try:r=fn()
   except Exception as e:
    traceback.print_exc();r=e
   if not self.closing:self.eventReady.emit(kind,(token,r))
  threading.Thread(target=background,daemon=True).start()
 def start(self):
  self.view.renderFrame()
  self.worker('boot',self.brain.start)
  self.worker('voice',Voice)
 def receive(self,kind,packet):
  token,r=packet
  if self.closing:return
  if kind=='boot':
   if isinstance(r,Exception):self.model.setText('模型未启动');self.notice.setText(str(r))
   else:
    self.loadSeconds=time.monotonic()-BOOT
    self.model.setText(f'●  Qwen 3.5 · 9B    已就绪   ·   启动 {self.loadSeconds:.1f} s');style(self.model,'ready')
  elif kind=='voice':
   if not isinstance(r,Exception):self.voice=r
   else:self.notice.setText('语音识别模型未加载，仍可打字')
  elif token!=self.serial:return
  elif kind=='asr':
   self.busy=False
   if isinstance(r,Exception) or not r:self.notice.setText('未识别到语音，请检查系统麦克风或改用键盘')
   else:
    self.fill(r);self.notice.setText(f'录音 {self.recordSec:.1f} s   识别 {time.monotonic()-self.asrStart:.2f} s，请核对后发送')
  elif kind=='plan':
   if isinstance(r,Exception):self.error(str(r));return
   cmds,dt=r;self.planSeconds=dt
   try:control.validate(self.sim,cmds)
   except ValueError as e:self.error(str(e));return
   self.execStart=time.monotonic();self.simStart=self.sim.d.time;self.commands=cmds;self.task=self.program();self.act='执行中';self.lastTick=time.monotonic();self.clock.start()
  self.updateButtons()
 def fill(self,s):
  self.text.setPlainText(s);self.text.setFocus()
 def updateStats(self):
  k=self.sim.held
  focus=k or getattr(self,'focusItem',None)
  mask=self.sim.contact(focus) if focus else 0
  lift=max(0,(self.sim.xyz(focus)[2]-ITEMS[focus][3])*1000) if focus else 0
  for el,text in zip(self.stats,[self.act,ITEMS[k][0] if k else '空手',f'{mask.bit_count()} / 5',f'{lift:.1f} mm']):el.setText(text)
 def updateButtons(self):
  self.send.setEnabled(self.brain.ready and not self.busy and not self.recording and not self.sim.failed)
  self.mic.setEnabled(bool(self.voice) and not self.busy and not self.sim.failed)
  for e in self.examples:e.setEnabled(not self.busy and not self.recording)
  self.text.setReadOnly(self.busy or self.recording)
  self.pauseBtn.setEnabled(self.task is not None);self.pauseBtn.setText('继续' if self.paused else '暂停')
  self.ready.setText('请重置' if self.sim.failed else '已暂停' if self.paused else '执行中' if self.task else '处理中' if self.busy else '录音中' if self.recording else '待命' if self.brain.ready else '准备中')
 def submit(self):
  if not self.send.isEnabled():return
  s=self.text.toPlainText().strip()
  if not 1<=len(s)<=160:self.notice.setText('请输入 1 至 160 字的指令');return
  self.started=time.monotonic();self.busy=True;self.act='规划中';self.ms.clear();self.updateButtons();self.updateStats()
  self.prompt=s
  self.plan.setPlainText('Qwen 正在根据桌面状态规划动作…')
  self.notice.setText('当前指令只控制仿真机械臂')
  held=self.sim.held;state=control.scene(self.sim)
  def plan():
   t=time.monotonic();cmds=self.brain.plan(s,held,state);return cmds,time.monotonic()-t
  self.worker('plan',plan)
 def progress(self,j):
  msg='<div style="color:#667690">'+html.escape(self.prompt)+'</div>'
  for i,cmd in enumerate(self.commands):
   color='#08775e' if i<j else '#284ee1' if i==j else '#8592a8'
   mark='✓' if i<j else str(i+1).zfill(2)
   msg+=f'<p style="color:{color};font-weight:600">{mark}　{control.describe(cmd)}</p>'
  if j==len(self.commands):msg+='<span style="color:#08775e">执行完成</span>'
  self.plan.setHtml(msg)
  if j>2:self.plan.verticalScrollBar().setValue(self.plan.verticalScrollBar().maximum())
 def program(self):
  for i,cmd in enumerate(self.commands):
   self.progress(i)
   if cmd.startswith('pick_'):self.focusItem=cmd[5:]
   self.act={'pick':'抓取并提升','place':'搬运与放下','home':'回到待机位','open':'张开手指','close':'合拢手指','point':'移动到上方'}[cmd.split('_')[0]]
   yield from control.run(self.sim,cmd)
  self.progress(len(self.commands))
 def advance(self):
  if not self.task or self.paused:return
  now=time.monotonic();n=max(1,min(50,round((now-self.lastTick)*500)));self.lastTick=now
  try:
   for i in range(n):next(self.task)
  except StopIteration:
   self.finishTiming();self.clock.stop();self.task=None;self.busy=False
   self.act='保持抓取' if self.sim.held else '待机'
   self.updateButtons();self.text.clear();self.text.setFocus()
   self.notice.setText('可以说“把它放到右托盘”' if self.sim.held else '动作已完成，可以继续输入')
  except Exception as e:
   self.sim.failed=True;self.error(str(e)+'。请重置场景')
  self.view.renderFrame();self.updateStats()
 def error(self,reason):
  if self.started is not None:self.timing.setText(f'本次未完成，已用 {time.monotonic()-self.started:.2f} s')
  self.started=None;self.ms.clear()
  self.clock.stop();self.busy=False;self.task=None;self.act='等待指令'
  self.plan.setPlainText(reason);self.updateStats();self.updateButtons()
 def reset(self):
  self.started=None;self.timing.clear();self.serial+=1;self.busy=False;self.task=None;self.paused=False;self.clock.stop()
  if self.recording:self.endRecord(True)
  self.sim.reset();self.focusItem=None;self.act='待机'
  self.notice.setText('场景已重置');self.plan.clear();self.ms.clear()
  self.text.clear();self.updateStats();self.updateButtons();self.view.renderFrame()
 def pause(self):
  if not self.task:return
  self.paused=not self.paused;self.lastTick=time.monotonic();self.updateButtons()
 def record(self):
  if self.recording:self.endRecord();return
  self.audio.clear();self.recording=True;self.mic.setText('停止录音');style(self.mic,'active')
  self.notice.setText('请说话，再点停止录音。最长 8 秒')
  self.updateButtons()
  self.rec=QProcess(self);p=self.rec
  p.readyReadStandardOutput.connect(lambda:self.audio.extend(bytes(p.readAllStandardOutput())) if p is self.rec else None)
  p.start('parec',['--raw','--format=s16le','--rate=16000','--channels=1','--latency-msec=60'])
  QTimer.singleShot(8000,lambda:self.endRecord() if self.rec is p and self.recording else None)
 def endRecord(self,cancel=False):
  if not self.recording:return
  self.recording=False;self.mic.setText('语音输入');style(self.mic,'')
  p=self.rec
  if p.state()!=QProcess.NotRunning:
   p.terminate()
   if not p.waitForFinished(500):p.kill();p.waitForFinished(200)
  self.audio.extend(bytes(p.readAllStandardOutput()));p.deleteLater();self.rec=None
  pcm=bytes(self.audio);self.audio.clear()
  if cancel:return
  if len(pcm)<8000 or np.max(np.abs(np.frombuffer(pcm,dtype='<i2').astype(float)))<100:
   self.notice.setText('没有收到有效声音，请检查 Ubuntu 的默认输入设备')
  else:
   self.busy=True;self.notice.setText('正在本机识别中文…')
   self.recordSec=len(pcm)/32000;self.asrStart=time.monotonic();self.worker('asr',lambda:self.voice.recognize(pcm))
  self.updateButtons()
 def closeEvent(self,e):
  self.closing=True;self.clock.stop()
  if self.recording:self.endRecord(True)
  self.brain.stop()
  if self.view.renderer:self.view.renderer.close();self.view.renderer=None
  e.accept()

def makeApp():
 QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
 QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
 app=QApplication(sys.argv);app.setApplicationName('EdgeHarness')
 return app
if __name__=='__main__':
 app=makeApp()
 lock=QLockFile(os.path.join(os.getenv('XDG_RUNTIME_DIR','/tmp'),'edgearm-'+str(os.getuid())+'.lock'))
 if not lock.tryLock(100):sys.exit(0)
 window=Window()
 window.showMaximized()
 sys.exit(app.exec_())
