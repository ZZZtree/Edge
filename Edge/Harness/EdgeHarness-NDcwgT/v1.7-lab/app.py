import os,sys,threading,time,html,traceback,math,json
BOOT=time.monotonic()
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'deps'))
os.environ.setdefault('MUJOCO_GL','egl')
from PyQt5.QtWidgets import (QApplication,QWidget,QLabel,QPushButton,QFrame,QHBoxLayout,QVBoxLayout,
    QPlainTextEdit,QTextBrowser,QDialog,QSpinBox,QSizePolicy,QShortcut)
from PyQt5.QtCore import Qt,pyqtSignal,QTimer,QProcess,QIODevice,QLockFile,QSize
from PyQt5.QtGui import QImage,QPixmap,QIcon,QKeySequence,QPainter,QColor,QPen
from tasks import Lab,mj,np
from world import ITEMS
from spatial import Free,free
from lid import Lid
from reports import Reports
from stress import Load
from PyQt5.QtWidgets import QCheckBox,QComboBox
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
  self.distance=1.66 if not top else 1.45
  if isinstance(self.sim,Lid) and not top:
   self.cam.lookat[:]=[0,-.042,.173];self.distance=1.04;self.cam.azimuth=104;self.cam.elevation=-25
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
  s=self.sim
  if isinstance(s,Lid):
   p.setRenderHint(QPainter.Antialiasing)
   p.setPen(Qt.NoPen);p.setBrush(QColor(247,250,255,239));p.drawRoundedRect(16,16,233,117,9,9)
   p.setPen(QColor('#233454'));p.drawText(29,40,f'夹持力  {s.normal:.1f} N   /   目标 {s.setting} N')
   p.setPen(QPen(QColor('#bcc8d6'),1));p.drawLine(29,97,235,97)
   y=97-int(s.setting*2.5);p.setPen(QPen(QColor('#3c56e8'),1,Qt.DashLine));p.drawLine(29,y,235,y)
   p.setPen(QPen(QColor('#008573'),2))
   last=None
   for i,row in enumerate(reversed(s.trace[-207:])):
    point=(235-i,97-round(min(20,row[3])*2.5))
    if last:p.drawLine(*point,*last)
    last=point
   p.setPen(QColor('#465977'));p.drawText(29,119,f'手腕 {np.rad2deg(s.yaw):.0f}°     瓶盖 {np.rad2deg(s.angle):.0f}°')
  if getattr(s,'pred',[]):
   r=s.pred[-1];left=self.width()-242
   p.setPen(Qt.NoPen);p.setBrush(QColor(247,250,255,240));p.drawRoundedRect(left,16,225,96,9,9)
   p.setPen(QColor('#263955'));p.drawText(left+13,40,f"物理预测  ·  第 {len(s.pred)} 轮")
   p.drawText(left+13,65,f"可行 {r['feasible']} / {r['batch']}    选中 #{1+r['winner']}")
   p.setPen(QColor('#087961'));p.drawText(left+13,91,f"前瞻 {r['horizon_ms']} ms    用时 {r['ms']:.1f} ms")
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
  self.setObjectName('main');self.setWindowTitle('EdgeHarness  ·  预测实验台 1.7')
  self.setWindowIcon(QIcon(str(ROOT/'logo.svg')))
  self.setStyleSheet((ROOT/'ui.qss').read_text())
  self.sim=Free();self.launching=False;self.pending=None;self.load=Load(self);self.brain=Brain();self.voice=None
  self.started=None;self.loadSeconds=None;self.resultTimes={};self.speechTimes=None;self.closing=False;self.serial=0;self.busy=False;self.task=None;self.paused=False
  self.recording=False;self.audio=bytearray();self.rec=None
  self.eventReady.connect(self.receive)
  self.resize(1440,880)
  root=box(self,True,0)
  head=frame('top');head.setFixedHeight(68);root.addWidget(head)
  row=box(head,pad=(24,0,24,0),gap=13)
  logo=QLabel();logo.setPixmap(self.windowIcon().pixmap(36,36));row.addWidget(logo)
  row.addWidget(txt('EdgeHarness','brand'));row.addWidget(txt('预测实验台 1.7','h'));row.addStretch()
  self.strategy=QComboBox()
  for code,name in [('r','1.7 分块与复用'),('m','1.7 加并行预测'),('h','1.6 固定分块'),('c','前缀复用与大块'),('g','视觉优化与整段')]:
   self.strategy.addItem('B  ·  '+name,code)
  self.strategy.setToolTip('仅用于 A/B 对照。A 为直接推理。并行预测仅适用物理预测任务。')
  self.strategy.setStyleSheet('QComboBox{padding:7px 10px;background:white;border:1px solid #b9c8d7;border-radius:7px;color:#253951}')
  row.addWidget(self.strategy)
  self.history=button('实验记录',self.openReports);row.addWidget(self.history)
  self.preload=button('预加载 Qwen',self.boot);row.addWidget(self.preload)
  self.model=txt('Qwen 3.5 · 9B    按需加载','tag');self.model.setFixedHeight(34);row.addWidget(self.model);row.addWidget(txt('Jetson AGX Orin','muted'))
  body=box(gap=18,pad=20);root.addLayout(body,1)
  left=frame();body.addWidget(left,1)
  layout=box(left,True,0,1);bar=box(gap=9,pad=(17,12,17,12));layout.addLayout(bar)
  self.modes=[button('自由操作',lambda:self.switch(-1),'go'),button('桌面清理',lambda:self.switch(0)),button('双手协作',lambda:self.switch(1)),button('力控旋盖',lambda:self.switch(2))]
  for b in self.modes:bar.addWidget(b)
  bar.addStretch()
  self.shuffle=button('换布局',self.changeLayout);bar.addWidget(self.shuffle)
  self.view=View(self.sim)
  bar.addWidget(button('俯视',lambda:self.view.reset(True)))
  bar.addWidget(button('默认视角',lambda:self.view.reset()))
  bar.addWidget(button('重置场景',self.reset))
  layout.addWidget(self.view,1)
  stripTitle=box(pad=(17,9,17,0));layout.addLayout(stripTitle)
  self.hint=txt('','muted',True);stripTitle.addWidget(self.hint,1)
  self.samples=QSpinBox();self.samples.setRange(4,12);self.samples.setSingleStep(4);self.samples.setValue(8)
  self.samples.setSuffix(' 条候选');self.samples.setMinimumWidth(108)
  self.samples.valueChanged.connect(self.configure);stripTitle.addWidget(self.samples)
  self.liftBox=QSpinBox();self.liftBox.setRange(80,140);self.liftBox.setValue(102);self.liftBox.setSuffix(' mm');self.liftBox.setPrefix('提升 ')
  self.liftBox.valueChanged.connect(self.configure);stripTitle.addWidget(self.liftBox)
  self.forceBox=QSpinBox();self.forceBox.setRange(5,16);self.forceBox.setValue(10);self.forceBox.setSuffix(' N')
  self.forceBox.setToolTip('五指法向接触力之和，仿真目标可设为 5 至 16 N')
  self.forceBox.valueChanged.connect(self.setForce);stripTitle.addWidget(self.forceBox)
  self.guard=QCheckBox('视觉联锁');self.guard.setChecked(True);self.guard.setToolTip('两组都使用相同规则。最新推理结果对应的画面超过 160 ms 时保持关节目标，继续物理仿真。');stripTitle.addWidget(self.guard)
  self.longMode=QCheckBox('完整 11 件');self.reverse=QCheckBox('B 先运行')
  stripTitle.addWidget(self.longMode);stripTitle.addWidget(self.reverse)
  self.compare=button('预设 A/B',lambda:self.load.start());stripTitle.addWidget(self.compare)
  self.custom=button('指令 A/B',self.customTrial,'go');stripTitle.addWidget(self.custom)
  self.custom.setToolTip('先填写任务。两轮都从当前布局的初始状态开始，复用同一份 Qwen 计划。')
  self.compare.setToolTip('重置并执行两轮相同的固定任务。A 直接调用，B 使用 Harness。')
  strip=box(pad=(17,10,17,9));layout.addLayout(strip)
  strip.addWidget(txt('拖动旋转   ·   滚轮缩放   ·   双击复位','small'));strip.addStretch()
  self.info=txt('','small');strip.addWidget(self.info)
  line(layout)
  row=box(gap=16,pad=(18,13,18,16));layout.addLayout(row)
  self.stats=[]
  self.headers=[]
  for h in ['当前动作','已收纳','接触手指','抽屉行程']:
   col=box(vertical=True,gap=3);row.addLayout(col,1);self.headers.append(txt(h,'muted'));col.addWidget(self.headers[-1])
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
  self.notice=txt('Enter 执行。指令 A/B 将从初始布局对照两次。','small',True);panel.addWidget(self.notice)
  panel.addSpacing(4);panel.addWidget(txt('示例指令   ·   点击填入','muted'))
  self.examples=[]
  for phrase in ['','','']:
   w=button(phrase,lambda _:self.fill(self.sender().text()),'example');self.examples.append(w);panel.addWidget(w)
  panel.addSpacing(4);line(panel)
  row=box();panel.addLayout(row);row.addWidget(txt('动作计划','h'));row.addStretch()
  self.inspect=button('模型输出',self.showRaw,'example');self.inspect.setEnabled(False);row.addWidget(self.inspect)
  self.ms=txt('','muted');row.addWidget(self.ms)
  self.plan=QTextBrowser();self.plan.setMinimumHeight(115);self.plan.setFocusPolicy(Qt.NoFocus);panel.addWidget(self.plan,1)
  self.plan.setHtml('<span style="color:#6e7e96">输入指令后，这里会显示 Qwen 生成的动作和执行进度。</span>')
  self.timing=txt('耗时从发送指令开始，直到机械臂完成动作。','muted',True);self.timing.setMinimumHeight(46);panel.addWidget(self.timing)
  self.watch=QTimer(self);self.watch.timeout.connect(self.elapsed);self.watch.start(100)
  foot=frame('foot');panel.addWidget(foot);f=box(foot,True,6,12)
  self.legend=txt('','muted',True);f.addWidget(self.legend);self.labels()
  self.act='待机';self.updateStats();self.updateButtons();self.text.setFocus()
  self.longMode.toggled.connect(lambda value:self.hint.setText('对照任务：完整桌面收纳' if value else '对照任务：双臂协同往返' if self.sim.dual else '对照任务：开抽屉、放印章、关抽屉'))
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
  self.worker('voice',Voice)
  if os.getenv('EDGE_PRELOAD')=='1':self.boot()
 def boot(self):
  if self.launching or self.brain.ready or self.load.running:return
  self.launching=True;self.launch_time=time.monotonic()
  self.model.setText('Qwen 3.5 · 9B    加载中')
  self.updateButtons()
  self.worker('boot',self.brain.start)
 def receive(self,kind,packet):
  token,r=packet
  if self.closing:return
  if kind=='boot':
   self.launching=False
   pending=self.pending;self.pending=None
   if isinstance(r,Exception):
    self.model.setText('模型未启动');self.notice.setText(str(r))
    self.brain.stop();self.brain=Brain()
    if pending is not None:self.error(str(r))
   else:
    self.loadSeconds=time.monotonic()-self.launch_time
    self.model.setText(f'●  Qwen 3.5 · 9B    已就绪   ·   启动 {self.loadSeconds:.1f} s');style(self.model,'ready')
    if pending is not None and token==self.serial:
     self.busy=False;self.updateButtons()
     self.submit(compare=pending,resume=True)
     return
  elif kind=='voice':
   if not isinstance(r,Exception):self.voice=r
   else:self.notice.setText('语音识别模型未加载，仍可打字')
  elif token!=self.serial:return
  elif kind=='asr':
   self.busy=False
   if isinstance(r,Exception) or not r:self.notice.setText('未识别到语音，请检查系统麦克风或改用键盘')
   else:
    self.fill(r);self.notice.setText(f'录音 {self.recordSec:.1f} s   识别 {time.monotonic()-self.asrStart:.2f} s，请核对后发送')
  elif kind in ('plan','benchmark'):
   if isinstance(r,Exception):self.error(str(r));return
   cmds,dt,raw,state=r;self.planSeconds=dt
   self.detail='Qwen 原始输出\n'+json.dumps(json.loads(raw),ensure_ascii=False,indent=2)+'\n\n输入场景\n'+state+'\n\n用户指令\n'+self.prompt
   self.inspect.setEnabled(True)
   try:cmds=control.expand(self.sim,cmds)
   except ValueError as e:self.error(str(e));return
   self.detail+='\n\n控制器展开后的任务\n'+'\n'.join(control.describe(c,self.sim) for c in cmds)
   if kind=='benchmark':
    self.load.start(cmds,self.prompt)
    self.inspect.setEnabled(True)
    return
   self.execStart=time.monotonic();self.simStart=self.sim.d.time;self.commands=cmds;self.task=self.program();self.act='执行中';self.lastTick=time.monotonic();self.clock.start()
  self.updateButtons()
 def showRaw(self):
  d=QDialog(self);d.setAttribute(Qt.WA_DeleteOnClose);d.setWindowTitle('模型输出与控制器任务');d.resize(540,540)
  view=QPlainTextEdit(d);view.setReadOnly(True);view.setPlainText(self.detail)
  QVBoxLayout(d).addWidget(view);d.show()
 def fill(self,s):
  self.text.setPlainText(s);self.text.setFocus()
 def openReports(self):
  self.dialog=Reports(self);self.dialog.show()
 def changeLayout(self):
  if self.busy or not free(self.sim):return
  self.sim.layout=(self.sim.layout+1)%6;self.reset()
  self.notice.setText(f'布局 {self.sim.layout} 已加载，两轮对照将复用这个布局')
 def configure(self,*args):
  self.sim.budget=self.samples.value()
  if free(self.sim):self.sim.lift_mm=self.liftBox.value()
 def setForce(self,value):
  if isinstance(self.sim,Lid):self.sim.setting=value;self.view.update()
 def labels(self):
  dual=self.sim.dual
  cap=isinstance(self.sim,Lid);self.forceBox.setVisible(cap)
  if cap:self.setForce(self.forceBox.value())
  simple=free(self.sim) or cap
  self.shuffle.setVisible(free(self.sim));self.samples.setVisible(simple);self.liftBox.setVisible(free(self.sim));self.configure()
  for b in (self.guard,self.reverse,self.compare):b.setVisible(True)
  self.info.setText('长件 586 mm  ·  偏载 75 g  ·  挡板 90 mm' if dual else '11 件杂物  ·  3 个分区  ·  抽屉行程 244 mm')
  self.hint.setText('对照任务：双臂协同往返' if dual else '对照任务：开抽屉、放印章、关抽屉')
  self.longMode.setVisible(not dual and not simple)
  self.longMode.setChecked(False)
  self.legend.setText('蓝区 → 绿区。两手同时扣住两端，越过挡板。倾角上限 8°，不得碰撞。' if dual else '抽屉：印章、橡皮、墨水瓶、胶带\n蓝盘：饮料罐、药瓶、杯子\n绿盘：包装盒、电池、便签、积木')
  examples=['双手合力将长件搬到后面的绿区','把长件送回前方蓝区','两只手一起把长件往返搬运一次'] if dual else ['拉开抽屉，把红色印章放进去，再关上','把所有文具收进抽屉并关好','帮我清理整张桌子，把所有物品分类收好']
  if simple:
   self.hint.setText('对照 · 堆叠、侧夹、搬运')
   self.info.setText('6 轴机械臂   ·   15 个手指关节')
   self.legend.setText('在侧夹提升和搬运时向前预测 240 ms，每执行约 120 ms 重新规划。对照组使用同一批候选参数。')
   examples=['把红色方块放在绿色块上，再从侧面夹起绿色块','把红色方块放到绿色方块上面','从侧边夹取绿色方块']
  if cap:
   self.hint.setText('对照 · 开盖、抬瓶、垫盖')
   self.info.setText('升降夹具   ·   脱扣角度 120°   ·   螺纹升程 6 mm')
   self.legend.setText('夹具抬起瓶身，手指将瓶盖垫在原位。松开后检查独立支撑。蓝虚线为目标力，绿线为实际合力。')
   examples=['把瓶盖放到瓶子下面','拧开瓶盖，把盖子放到右托盘','夹住瓶盖，先不要拧开']
  for b,text in zip(self.examples,examples):b.setText(text)
  self.text.setPlaceholderText(examples[0])
  for h,v in zip(self.headers,['当前动作','左手 / 右手接触','最大倾角','双侧承重'] if dual else ['当前动作','已收纳','接触手指','抽屉行程']):h.setText(v)
  if simple:
   for h,v in zip(self.headers,['当前动作','手中物品','接触手指','物体提升']):h.setText(v)
  if cap:
   for h,v in zip(self.headers,['当前动作','接触手指','螺纹状态','瓶盖升高']):h.setText(v)
  for i,b in enumerate(self.modes):style(b,'go' if i==(3 if cap else 0 if simple else 1+dual) else '')
 def switch(self,dual):
  current=2 if isinstance(self.sim,Lid) else -1 if free(self.sim) else int(self.sim.dual)
  if self.busy or dual==current:return
  if self.view.renderer:self.view.renderer.close();self.view.renderer=None
  self.view.sim=self.sim=Lid() if dual==2 else Free() if dual==-1 else Lab(bool(dual));self.labels();self.view.reset();self.reset()
 def updateStats(self):
  s=self.sim
  phase=s.phase if self.task else self.act
  if self.load.active and self.load.blocked:phase='等待新画面'
  if isinstance(s,Lid):
   self.headers[-1].setText('瓶底高度' if s.raised else '瓶盖升高')
   if s.raised:self.info.setText('瓶底独立支撑已验证' if s.checked else f'夹具提升 {s.raised*1000:.1f} mm   ·   瓶底高度 {s.pos()[2]*1000:.1f} mm')
   else:self.info.setText('升降夹具   ·   脱扣角度 120°   ·   螺纹升程 6 mm')
   vals=[phase,f'{s.contact("lid").bit_count()} / 5','已脱扣' if s.released else '咬合中',f'{s.pos()[2]*1000:.1f} mm' if s.raised else '已放置' if s.done else f'{max(0,s.height*1000):.1f} mm']
  elif free(s):
   k=s.held or s.focus
   vals=[phase,ITEMS[s.held][0] if s.held else '空手',f'{s.contact(k).bit_count() if k else 0} / 5',f'{max(0,(s.xyz(k)[2]-ITEMS[k][3])*1000) if k else 0:.1f} mm']
  elif s.dual:
   l,r=s.masks('beam')
   vals=[phase,f'{l.bit_count()} 指 / {r.bit_count()} 指',f'{s.tilt:.3f}°',f'{s.together*.002:.2f} s']
  else:
   n=s.contact(s.focus).bit_count() if s.focus else 0
   vals=[phase,f'{len(s.done)} / 11',f'{n} / 5',f'{max(0,s.rail()*1000):.1f} mm']
  for el,text in zip(self.stats,vals):el.setText(text)
   # A rotated object can be carried between separate natural-language commands.
  if free(s) and s.lifted:
   self.info.setText(f'最大水平偏差 {s.drift*1000:.2f} mm   ·   手指触碰上层 {s.upper_hits} 步')
  elif free(s) and s.regulating:
   self.info.setText(f'指端合力 {s.normal:.1f} N  ·  目标 {s.goal:.0f} N  ·  腕角 {np.rad2deg(s.yaw):.0f}°')
  elif free(s):self.info.setText(f'布局 {s.layout}   ·   6 轴机械臂   ·   15 个手指关节')
 def updateButtons(self):
  self.history.setEnabled(not self.busy and not self.recording)
  for b in (self.samples,self.liftBox,self.shuffle):b.setEnabled(not self.busy and not self.recording)
  self.forceBox.setEnabled(not self.busy and not self.recording and not self.sim.held)
  for b in self.modes+[self.strategy,self.compare,self.longMode,self.reverse,self.guard]:b.setEnabled(not self.busy and not self.recording)
  self.preload.setVisible(not self.brain.ready and not self.launching)
  self.preload.setEnabled(not self.busy and not self.recording)
  self.compare.setEnabled(not self.busy and not self.recording and not self.launching)
  self.send.setEnabled(not self.launching and not self.busy and not self.recording and not self.sim.failed)
  self.custom.setEnabled(self.send.isEnabled())
  self.mic.setEnabled(bool(self.voice) and not self.busy and not self.sim.failed)
  for e in self.examples:e.setEnabled(not self.busy and not self.recording)
  self.text.setReadOnly(self.busy or self.recording)
  self.pauseBtn.setEnabled(self.task is not None and not self.load.running);self.pauseBtn.setText('继续' if self.paused else '暂停')
  self.ready.setText('请重置' if self.sim.failed else '已暂停' if self.paused else '执行中' if self.task else '处理中' if self.busy else '录音中' if self.recording else '加载中' if self.launching else '待命')
 def customTrial(self):
  s=self.text.toPlainText().strip()
  if not 1<=len(s)<=160:
   self.notice.setText('请先填入 1 至 160 字的完整任务，再点指令 A/B');return
  self.reset();self.fill(s);self.submit(compare=True)
 def submit(self,checked=False,compare=False,resume=False):
  if not self.send.isEnabled():return
  s=self.text.toPlainText().strip()
  if not 1<=len(s)<=160:self.notice.setText('请输入 1 至 160 字的指令');return
  if not resume:self.started=time.monotonic()
  self.busy=True
  if not self.brain.ready:
   self.pending=compare
   self.plan.setPlainText('首次发送，正在加载 Qwen。后续指令复用已加载的模型。')
   self.boot();return
  self.act='规划中';self.ms.clear();self.updateButtons();self.updateStats()
  self.prompt=s;self.inspect.setEnabled(False)
  self.plan.setPlainText('Qwen 正在根据桌面状态规划动作…')
  self.notice.setText('当前指令只控制仿真机械臂')
  held=self.sim.held;state=control.scene(self.sim)
  def plan():
   t=time.monotonic();cmds=self.brain.plan(s,held,state);return cmds,time.monotonic()-t,self.brain.last['raw'],state
  self.worker('benchmark' if compare else 'plan',plan)
 def progress(self,j):
  msg='<div style="color:#667690">'+html.escape(self.prompt)+'</div>'
  for i,cmd in enumerate(self.commands):
   color='#08775e' if i<j else '#284ee1' if i==j else '#8592a8'
   mark='✓' if i<j else str(i+1).zfill(2)
   msg+=f'<p style="color:{color};font-weight:600">{mark}　{control.describe(cmd,self.sim)}</p>'
  if j==len(self.commands):msg+='<span style="color:#08775e">执行完成</span>'
  self.plan.setHtml(msg)
  if j>2:self.plan.verticalScrollBar().setValue(int(self.plan.verticalScrollBar().maximum()*j/max(1,len(self.commands))))
 def program(self):
  for i,cmd in enumerate(self.commands):
   self.progress(i)
   self.act='执行中'
   yield from control.run(self.sim,cmd)
  self.progress(len(self.commands))
 def advance(self):
  if not self.task or self.paused:return
  now=time.monotonic();n=max(1,min(50,round((now-self.lastTick)*500)));self.lastTick=now
  try:
   if self.load.active and self.load.stale():
    self.load.holdTicks+=n
    for i in range(n):self.sim.step()
   else:
    for i in range(n):next(self.task)
  except StopIteration:
   if self.load.active:
    self.load.stop();self.updateButtons();self.updateStats();return
   if getattr(self.sim,'pred',[]):
    self.detail+='\n\n物理预测各轮结果\n'+json.dumps(self.sim.pred,ensure_ascii=False,indent=2)
   self.finishTiming();self.clock.stop();self.task=None;self.busy=False
   self.act='保持抓取' if self.sim.held else '待机'
   self.updateButtons();self.text.clear();self.text.setFocus()
   if isinstance(self.sim,Lid):
    self.notice.setText('已取下，可指定左、右托盘' if self.sim.off and self.sim.held else '瓶盖已夹稳，可继续旋开' if self.sim.held else '完成，重置可再试一次')
    self.saveTrace()
   else:self.notice.setText('可以说“把它放到右托盘”' if self.sim.held else '动作已完成，可以继续输入')
  except Exception as e:
   if self.load.active:
    self.sim.failed=True;self.load.failure=str(e);self.load.stop();self.updateButtons();return
   if self.load.running:self.load.cancel()
   if isinstance(self.sim,Lid):self.saveTrace()
   self.sim.failed=True;self.error(str(e)+'。请重置场景')
  self.view.renderFrame();self.updateStats()
  if self.load.active:self.load.step()
 def saveTrace(self):
  try:
   path=self.sim.save()
   self.detail+='\n\n力控记录\n'+str(path)
  except OSError:self.notice.setText('无法保存本次力控记录')
 def error(self,reason):
  if self.started is not None:self.timing.setText(f'本次未完成，已用 {time.monotonic()-self.started:.2f} s')
  self.started=None;self.ms.clear()
  self.clock.stop();self.busy=False;self.task=None;self.act='等待指令'
  self.plan.setPlainText(reason);self.updateStats();self.updateButtons()
 def reset(self):
  self.pending=None;self.load.cancel();self.started=None;self.timing.clear();self.serial+=1;self.busy=False;self.task=None;self.paused=False;self.clock.stop()
  if self.recording:self.endRecord(True)
  self.sim.reset();self.focusItem=None;self.act='待机'
  self.inspect.setEnabled(False);self.notice.setText('场景已重置');self.plan.clear();self.ms.clear()
  self.text.clear();self.updateStats();self.updateButtons();self.view.renderFrame()
 def pause(self):
  if not self.task or self.load.running:return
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
  self.closing=True;self.clock.stop();self.load.cancel()
  if self.recording:self.endRecord(True)
  self.brain.stop()
  if self.view.renderer:self.view.renderer.close();self.view.renderer=None
  e.accept()

def makeApp():
 QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
 QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
 app=QApplication(sys.argv);app.setApplicationName('EdgeLab')
 return app
if __name__=='__main__':
 app=makeApp()
 lock=QLockFile(os.path.join(os.getenv('XDG_RUNTIME_DIR','/tmp'),'edgelab17-'+str(os.getuid())+'.lock'))
 if not lock.tryLock(100):sys.exit(0)
 window=Window()
 window.view.reset()
 window.showMaximized()
 sys.exit(app.exec_())
