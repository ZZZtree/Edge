import sys,os,queue,traceback
from PyQt5 import QtWidgets as W,QtCore as C,QtGui as G
from cup_sim import Sim,observe,plane,np,time
from follow_policy import Follow
for k in ('QT_QPA_PLATFORM_PLUGIN_PATH','QT_QPA_FONTDIR'):
    if 'cv2' in os.environ.get(k,''):os.environ.pop(k)

from net import Runtime,Vision
from eh import BASE
from voice import Voice
from mix import Session,Patch
from control import Control
import threading,cv2
cv2.setNumThreads(1)
DEFAULT=(16,'edf',1,1)
class Worker(C.QThread):
    status=C.pyqtSignal(str)
    def __init__(self):
        super().__init__()
        self.target=(440,-320)
        self.hide=False;self.frame=None
        self.ctl=None;self.voice=None;self.n=None
        self.pick=None;self.switch=None
        self.halt=threading.Event();self.ack=threading.Event()
        self.reset=threading.Event();self.guard=threading.Lock()
        self.config=DEFAULT;self.monitor='加载模型中';self.busy=False
        self.tidy_steps=0;self.ready_step=0;self.tidy_start=False;self.seed=8200;self.span=10
        self.last_stop=0;self.gen=0;self.net_on=True
    def stop_now(self):
        with self.guard:
            self.reset.clear()
            if not self.halt.is_set():
                self.last_stop=time.monotonic();self.halt.set()
                print("LATCH",self.tidy_steps,getattr(self,'ticks',0))
            self.switch=None;self.pick=None
        if self.n:self.n.cancel()
        if self.voice:self.voice.toggle(False)
    def put(self,t):
        if t.strip()=='急停':self.stop_now();return
        if self.halt.is_set():return
        if self.busy:
            if t in ('停止','停止运动','取消'):self.stop_now()
            else:self.status.emit('六件整理中，按紧急停止可中止')
            return
        c=self.ctl
        if c:self.voice.cut();c.submit(t)
        else:self.status.emit('初始化中，请稍后重新输入')
    def run(self):
        s=n=v=None
        try:
            n=self.n=Runtime();n.configure(*DEFAULT)
            v=Vision(n);v.start()
            self.voice=Voice(n,self.put,self.status.emit)
            shape='cup';self.switch=self.switch or shape
            cfg=DEFAULT
            while not self.isInterruptionRequested():
                t=time.monotonic()
                if self.halt.is_set():
                    if not self.ack.is_set():
                        if self.ctl:self.ctl.close();self.ctl=None
                        self.voice.toggle(False)
                        self.gen+=1;self.frame=None
                        print('FROZEN',self.tidy_steps,s.w.ticks if s else '-')
                        self.ack.set()
                        print('STOP_ACK_MS',round(1000*(time.monotonic()-self.last_stop),2))
                    if not self.reset.wait(.04):continue
                    with self.guard:
                        if not self.reset.is_set():continue
                        self.switch=shape;self.reset.clear();self.ack.clear();self.halt.clear()
                    continue
                if self.switch:
                    selected=self.switch;self.switch=None
                    if self.ctl:self.ctl.close();self.ctl=None
                    if s:s.close();s=None
                    self.gen+=1;self.frame=None
                    if selected=='tidy':
                        self.busy=True;self.tidy_start=False;self.tidy_steps=0
                        try:
                            import cleanup
                            msg=cleanup.run(self,n,self.seed)
                            print('TIDY',msg);self.status.emit(msg)
                        except Exception as e:
                            print('TIDY_EXIT',str(e));self.status.emit(str(e))
                        finally:self.busy=False
                        if self.halt.is_set():continue
                        selected=shape
                    shape=selected
                    s=Sim(shape);s.halt=self.halt;g=Session(s);p=g.p
                    self.ctl=Control(n,g,self.status.emit,self.voice.say)
                    pos=np.array([440.,-320.]);self.target=tuple(pos)
                    self.pick=(709,317) if shape!='cup' else None
                    if self.halt.is_set():continue
                if cfg!=self.config and not self.ctl.work and (not v.job or v.job.done()):
                    cfg=self.config;n.configure(*cfg)
                d=np.array(self.target)-pos
                pos+=d/max(1,np.linalg.norm(d)/4)
                ims=s.snap(pos)
                if self.hide:ims[0]=np.zeros_like(ims[0])
                pick=self.pick;self.pick=None
                if pick and p.state not in ('IDLE','STOPPED','DONE'):self.ctl.submit('停止')
                if pick:g.tracker=Patch()
                if self.halt.is_set():continue
                xy=n.track(lambda:g.tracker.read(ims[0],pick))
                if self.halt.is_set():continue
                self.ctl.poll()
                if self.halt.is_set():continue
                self.ticks=s.w.ticks
                g.step(xy)
                self.ticks=s.w.ticks
                if self.halt.is_set():continue
                if self.net_on and not self.hide and p.state not in ('STOPPED','DONE'):
                    boxes=v.update(ims[0],self.gen,.16)
                    head=ims[0].copy()
                    for label,score,(x,y,b,h) in boxes[:4]:
                        if score<.14:continue
                        cv2.rectangle(head,(x,y),(x+b,y+h),(55,224,186),2)
                        cv2.putText(head,label+' %.2f'%score,(x,max(16,y-5)),0,.52,(55,224,186),2)
                    ims[0]=head
                stats=n.stats()
                self.monitor=f'{cfg[0]} token   {cfg[1].upper()}   让行 {cfg[2]}    |    回路 {(time.monotonic()-t)*1000:.0f} ms    请求 {int(stats[0])}    软超期 {int(stats[6])}'
                self.frame=(ims,p.state,p.gap,p.speed,p.version,g.left or '—',shape)
                time.sleep(max(0,.04-(time.monotonic()-t)))
        except Exception as exc:
            traceback.print_exc();self.status.emit('仿真中止 '+str(exc))
        finally:
            if self.voice:self.voice.close()
            if self.ctl:self.ctl.close();self.ctl=None
            if s:s.close()
            if v:v.close()
            self.n=None
            if n:print('pool',n.stats());n.close()
class Window(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Edge Duplex v3   /   持续跟随 · MuJoCo')
        self.setStyleSheet('QWidget{background:#111c28;color:#dce9f5;font-size:15px} QPushButton,QLineEdit{padding:8px;background:#224868;border-radius:6px} QPushButton:hover{background:#327eaa}')
        v=W.QVBoxLayout(self)
        emergency=W.QHBoxLayout();v.addLayout(emergency)
        self.banner=W.QLabel('仿真  /  等待加载')
        self.banner.setStyleSheet('font-size:18px;font-weight:bold;color:#69dfc6')
        emergency.addWidget(self.banner,1)
        self.unlatch=W.QPushButton('手动复位 · 重建场景')
        self.unlatch.setEnabled(False)
        self.stopbtn=W.QPushButton('紧急停止   ESC')
        self.stopbtn.setFixedSize(238,55)
        self.stopbtn.setStyleSheet('QPushButton{background:#d62236;color:white;font-weight:bold;font-size:22px;border:2px solid #ff7b86;border-radius:10px} QPushButton:pressed{background:#860b19}')
        emergency.addWidget(self.unlatch);emergency.addWidget(self.stopbtn)
        self.stopbtn.pressed.connect(self.trip)
        self.unlatch.clicked.connect(self.reset)
        self.key=W.QShortcut(G.QKeySequence('Esc'),self);self.key.activated.connect(self.trip)
        self.key.setContext(C.Qt.ApplicationShortcut)
        self.body=W.QWidget();v.addWidget(self.body)
        v=W.QVBoxLayout(self.body);v.setContentsMargins(0,0,0,0)
        setup=W.QHBoxLayout();v.addLayout(setup)
        self.cfgs=[DEFAULT]+[c for c in [(16,'edf',1,0),(8,'edf',1,0),(32,'edf',1,0),(64,'edf',1,0),(512,'edf',1,0),(16,'priority',1,0),(16,'fifo',1,0),(16,'edf',0,0),(32,'edf',1,1)] if c!=DEFAULT]
        self.combo=W.QComboBox()
        self.combo.addItems([f"{a} token / {b.upper()} / {'让行' if c else '不让行'} / {'精简' if d else '标准'}" for a,b,c,d in self.cfgs])
        self.combo.currentIndexChanged.connect(lambda i:setattr(self.w,'config',self.cfgs[i]))
        setup.addWidget(self.combo)
        net=W.QCheckBox('YOLO-World');net.setChecked(True)
        net.toggled.connect(lambda b:setattr(self.w,'net_on',b))
        setup.addWidget(net)
        setup.addStretch()
        self.seed=W.QSpinBox();self.seed.setRange(0,999999);self.seed.setValue(8200)
        setup.addWidget(W.QLabel('种子'));setup.addWidget(self.seed)
        self.drift=W.QSpinBox();self.drift.setRange(0,25);self.drift.setValue(10)
        self.drift.setSuffix(' mm');self.drift.setPrefix('±')
        setup.addWidget(self.drift)
        self.tidy=W.QPushButton('六件整理 · 双臂交接')
        self.tidy.clicked.connect(self.begin_tidy)
        setup.addWidget(self.tidy)
        self.state=W.QLabel('正在载入双臂场景 …')
        v.addWidget(self.state)
        row=W.QHBoxLayout();v.addLayout(row)
        self.cams=[]
        side=W.QVBoxLayout()
        for i in range(3):
            a=W.QLabel()
            a.setFixedSize(*((736,460) if not i else (336,210)))
            self.cams.append(a)
            if not i:row.addWidget(a)
            else:
                side.addWidget(W.QLabel(['','左腕','右腕'][i]))
                side.addWidget(a)
        row.addLayout(side)
        self.w=Worker()
        if app.primaryScreen().availableGeometry().height()<940:
            self.cams[0].setFixedSize(512,320)
            for a in self.cams[1:]:a.setFixedSize(224,140)
        self.cams[0].mousePressEvent=self.drag
        self.cams[0].mouseMoveEvent=self.drag
        v.addWidget(W.QLabel('在主画面右侧桌面按住并拖动，移动目标，右键重新选取顶面中心。视野恢复后连续检测 3 帧再跟随。'))
        bar=W.QHBoxLayout();v.addLayout(bar)
        for cmd in ['跟随','慢一点','快一点','靠近一点','远一点','状态','暂停','继续','停止']:
            b=W.QPushButton(cmd);bar.addWidget(b)
            b.clicked.connect(lambda _,c=cmd:self.w.put(c))
        box=W.QCheckBox('遮挡头摄');bar.addWidget(box)
        box.toggled.connect(lambda x:setattr(self.w,'hide',x))
        triggers=W.QHBoxLayout();v.addLayout(triggers)
        for cmd in ('跟随3秒','杯子移动后再跟随'):
            button=W.QPushButton(cmd);triggers.addWidget(button)
            button.clicked.connect(lambda _,c=cmd:self.w.put(c))
        triggers.addWidget(W.QLabel('计时仅累计有效跟随的仿真时间'))
        for cmd in ['协作演示']:
            b=W.QPushButton(cmd);b.clicked.connect(lambda _:self.w.put('协作演示'));triggers.addWidget(b)
        opts=W.QHBoxLayout();v.addLayout(opts)
        for label,key in [('杯子','cup'),('蓝盒','box'),('绿罐','can')]:
            b=W.QPushButton('重置 · '+label)
            b.clicked.connect(lambda _,k=key:setattr(self.w,'switch',k))
            opts.addWidget(b)
        self.mic=W.QCheckBox('语音 · 戴耳机后说“小助手，开始跟随”')
        self.mic.setEnabled(False)
        self.mic.toggled.connect(lambda on:self.w.voice.toggle(on))
        opts.addWidget(self.mic)
        self.edit=W.QLineEdit();self.edit.setPlaceholderText('输入指令并回车，例如  让右手跟着我的杯子移动')
        self.edit.returnPressed.connect(self.send)
        v.addWidget(self.edit)
        self.reply=W.QLabel('仅仿真  /  加载 Qwen 9B 和语音识别  /  Esc 紧急停止')
        v.addWidget(self.reply)
        self.w.status.connect(self.reply.setText)
        self.timer=C.QTimer(self);self.timer.timeout.connect(self.draw);self.timer.start(30)
        self.body.setEnabled(False);self.w.start()
    def begin_tidy(self):
        if self.w.busy or self.w.halt.is_set():return
        self.w.seed=self.seed.value();self.w.span=self.drift.value()
        self.w.put('停止');self.w.switch='tidy'
        self.reply.setText('固定目标  ·  蓝色短柱放左侧，绿色放右侧，两根橙杆交接换边')
    def trip(self):
        self.w.stop_now()
        self.banner.setText('急停锁定  /  禁止动作与新指令')
        self.banner.setStyleSheet('font-size:20px;color:#ff7789;font-weight:bold')
        self.mic.setChecked(False)
        self.body.setEnabled(False);self.unlatch.setEnabled(False)
        self.edit.clear();self.reply.setText('已中止任务，复位后需要重新发出指令')
    def reset(self):
        if self.w.ack.is_set():
            self.w.reset.set();self.unlatch.setEnabled(False)
            self.banner.setText('复位中')
    def send(self):
        t=self.edit.text().strip()
        if t=='急停':self.trip()
        elif t in ('整理台面','收拾桌面','六件整理','请完成收拾'):self.begin_tidy()
        else:self.w.put(t)
        self.edit.clear()
    def keyPressEvent(self,e):
        if e.key()==C.Qt.Key_Escape:self.trip()
    def drag(self,e):
        if e.buttons()&C.Qt.RightButton:
            self.w.pick=(int(e.x()*960/self.cams[0].width()),int(e.y()*600/self.cams[0].height()))
        if e.buttons()&C.Qt.LeftButton and e.y()>100:
            self.w.target=tuple(np.clip(plane(e.x()*960/self.cams[0].width(),e.y()*600/self.cams[0].height()),[395,-365],[490,-230]))
    def draw(self):
        if self.w.halt.is_set():
            if self.body.isEnabled():self.trip()
            self.unlatch.setEnabled(self.w.ack.is_set() and not self.w.reset.is_set())
            return
        item=self.w.frame
        if item is None:return
        ims,state,gap,speed,rev,left,shape=item
        self.body.setEnabled(True)
        self.banner.setStyleSheet('font-size:16px;font-weight:bold;color:#69dfc6')
        self.banner.setText('六件整理  /  三摄 RGB' if self.w.busy else self.w.monitor)
        self.mic.setEnabled(True)
        self.tidy.setEnabled(not self.w.busy)
        self.state.setText(str(left) if state=='整理' else f'EDGE    /    右手跟随      {state}        侧向偏移 {gap} mm      关节速度上限 ×{speed:.2f}      版本 {rev}     左臂 {left}    {shape}')
        for a,im in zip(self.cams,ims):
            q=G.QImage(im.data,960,600,im.strides[0],G.QImage.Format_RGB888)
            a.setPixmap(G.QPixmap.fromImage(q).scaled(a.size()))
    def closeEvent(self,e):
        self.w.stop_now();self.w.requestInterruption();self.w.wait();e.accept()
app=W.QApplication(sys.argv)
win=Window();win.show()
if '--test' in sys.argv:
    from PyQt5.QtTest import QTest
    t0=time.monotonic();stage=0;when=0
    def check():
        global stage,when
        w=win.w;now=time.monotonic()
        if now-t0>220:
            print('FAIL timeout',stage,win.reply.text());win.timer.stop();win.close();app.exit(1);return
        def advance():
            global stage,when
            stage+=1;when=time.monotonic();print('STAGE',stage)
        if stage==0 and w.frame and win.body.isEnabled():
            win.w.put('协作演示');advance()
        elif stage==1 and w.frame and w.frame[5]=='lift':
            win.grab().save(str(BASE/'window.png'));w.put('动作太快，放缓些');advance()
        elif stage==2 and (w.ctl.work or now-when>.4):
            win.stopbtn.click();w.put('继续');advance()
        elif stage in (3,6) and win.unlatch.isEnabled():
            if now-when<.42:return
            assert w.halt.is_set() and w.ctl is None
            win.grab().save(str(BASE/'stopped.png'))
            win.unlatch.click();advance()
        elif stage in (4,7) and w.frame and w.frame[1]=='IDLE' and win.body.isEnabled():
            if stage==4:win.tidy.click()
            else:win.w.put('协作演示')
            advance()
        elif stage==5 and w.tidy_steps>=1800:
            win.edit.setFocus();QTest.keyClick(win.edit,C.Qt.Key_Escape);print('ESC',w.halt.is_set(),w.tidy_steps);advance()
        elif stage==8 and w.frame and w.frame[1]=='DONE':
            print('PASS stop + reset + tidy stop + restart',w.tidy_steps)
            win.tidy.click();advance()
        elif stage==9 and w.busy:advance()
        elif stage==10 and w.busy and w.tidy_steps>9000 and w.tidy_steps<9300:
            if not getattr(w,'shot',False):win.grab().save(str(BASE/'tidy.png'));w.shot=True
        elif stage==10 and not w.busy and w.frame and w.frame[1]=='IDLE':
            print('FINAL',win.reply.text());win.timer.stop();win.close()
    win.timer.timeout.connect(check)
sys.exit(app.exec_())

