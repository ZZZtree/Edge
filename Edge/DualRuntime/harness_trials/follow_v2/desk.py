import sys,os,queue,traceback
from PyQt5 import QtWidgets as W,QtCore as C,QtGui as G
from cup_sim import Sim,observe,plane,np,time
from follow_policy import Follow
for k in ('QT_QPA_PLATFORM_PLUGIN_PATH','QT_QPA_FONTDIR'):
    if 'cv2' in os.environ.get(k,''):os.environ.pop(k)

from eh import Native
from voice import Voice
from mix import Session,Patch
from control import Control
class Worker(C.QThread):
    status=C.pyqtSignal(str)
    def __init__(self):
        super().__init__()
        self.target=(440,-320)
        self.hide=False
        self.frame=None
        self.ctl=None;self.voice=None
        self.pick=None;self.switch=None
    def put(self,t):
        if self.ctl:
            self.voice.cut();self.ctl.submit(t)
        else:self.status.emit('初始化中，请稍后重新输入')
    def run(self):
        s=n=None
        try:
            n=Native();s=Sim()
            g=Session(s);p=g.p
            self.voice=Voice(n,self.put,self.status.emit)
            self.ctl=Control(n,g,self.status.emit,self.voice.say)
            self.status.emit('就绪。右键点选物体顶面中心，左键拖动。语音默认关闭。')
            pos=np.array(self.target,dtype=float)
            shape='cup'
            while not self.isInterruptionRequested():
                t=time.monotonic()
                if self.switch:
                    shape=self.switch;self.switch=None
                    self.ctl.close();self.ctl=None
                    s.close();s=Sim(shape);g=Session(s);p=g.p
                    self.ctl=Control(n,g,self.status.emit,self.voice.say)
                    pos=np.array([440.,-320.]);self.target=tuple(pos)
                    self.pick=(709,317) if shape!='cup' else None
                    self.status.emit('新场景已重置，请重新发出指令')
                d=np.array(self.target)-pos
                pos+=d/max(1,np.linalg.norm(d)/4)
                ims=s.snap(pos)
                if self.hide:ims[0]=np.zeros_like(ims[0])
                pick=self.pick;self.pick=None
                if pick and p.state not in ('IDLE','STOPPED','DONE'):
                    self.ctl.submit('停止')
                if pick:g.tracker=Patch()
                xy=n.track(lambda:g.tracker.read(ims[0],pick))
                self.ctl.poll()
                g.step(xy)
                self.frame=(ims,p.state,p.gap,p.speed,p.version,g.left or '—',shape)
                time.sleep(max(0,.04-(time.monotonic()-t)))
        except Exception as exc:
            traceback.print_exc();self.status.emit('仿真中止 '+str(exc))
        finally:
            if self.voice:self.voice.close()
            if self.ctl:self.ctl.close();self.ctl=None
            if s:s.close()
            if n:print('pool',n.stats());n.close()
class Window(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Edge Duplex v2   /   持续跟随 · MuJoCo')
        self.setStyleSheet('QWidget{background:#111c28;color:#dce9f5;font-size:15px} QPushButton,QLineEdit{padding:8px;background:#224868;border-radius:6px} QPushButton:hover{background:#327eaa}')
        v=W.QVBoxLayout(self)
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
        self.reply=W.QLabel('仅仿真  /  加载 Qwen 9B 和语音识别  /  Esc 停止跟随')
        v.addWidget(self.reply)
        self.w.status.connect(self.reply.setText)
        self.timer=C.QTimer(self);self.timer.timeout.connect(self.draw);self.timer.start(30)
        self.w.start()
    def send(self):
        self.w.put(self.edit.text());self.edit.clear()
    def keyPressEvent(self,e):
        if e.key()==C.Qt.Key_Escape:self.w.put('停止')
    def drag(self,e):
        if e.buttons()&C.Qt.RightButton:
            self.w.pick=(int(e.x()*960/736),int(e.y()*600/460))
        if e.buttons()&C.Qt.LeftButton and e.y()>100:
            self.w.target=tuple(np.clip(plane(e.x()*960/736,e.y()*600/460),[395,-365],[490,-230]))
    def draw(self):
        item=self.w.frame
        if item is None:return
        ims,state,gap,speed,rev,left,shape=item
        self.mic.setEnabled(True)
        self.state.setText(f'EDGE    /    右手跟随      {state}        侧向偏移 {gap} mm      关节速度上限 ×{speed:.2f}      版本 {rev}     左臂 {left}    {shape}')
        for a,im in zip(self.cams,ims):
            q=G.QImage(im.data,960,600,im.strides[0],G.QImage.Format_RGB888)
            a.setPixmap(G.QPixmap.fromImage(q).scaled(a.size()))
    def closeEvent(self,e):
        self.w.requestInterruption();self.w.wait();e.accept()
app=W.QApplication(sys.argv)
win=Window();win.show()
if '--test' in sys.argv:
    end=time.monotonic()+110
    steps=['请一直追踪桌面上的杯子','请让我靠近一些','停止','协作演示']
    count=0
    def check():
        global count
        count+=1
        if win.w.frame and steps:
            st=win.w.frame[1]
            if len(steps)==4 or (len(steps)==3 and st=='RUNNING') or (len(steps)==2 and win.w.ctl.work is not None) or (len(steps)==1 and st=='STOPPED'):
                win.edit.setText(steps.pop(0));win.send()
        elif not steps and win.w.frame[1]=='DONE':
            print('OK',win.w.frame[1:],win.w.ctl.g.log)
            win.timer.stop();win.close()
        if time.monotonic()>end:
            print('TIMEOUT',win.state.text(),win.reply.text());win.timer.stop();win.close();app.exit(1)
    win.timer.timeout.connect(check)
sys.exit(app.exec_())
