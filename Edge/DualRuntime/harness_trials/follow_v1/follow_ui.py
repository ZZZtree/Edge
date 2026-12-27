import sys,os,queue,traceback
from PyQt5 import QtWidgets as W,QtCore as C,QtGui as G
from cup_sim import Sim,observe,plane,np,time
from follow_policy import Follow
for k in ('QT_QPA_PLATFORM_PLUGIN_PATH','QT_QPA_FONTDIR'):
    if 'cv2' in os.environ.get(k,''):os.environ.pop(k)

class Worker(C.QThread):
    status=C.pyqtSignal(str)
    def __init__(self):
        super().__init__()
        self.target=(440,-320)
        self.hide=False
        self.commands=queue.Queue()
        self.frame=None
    def run(self):
        s=None
        try:
            s=Sim()
            p=Follow()
            pos=np.array(self.target,dtype=float)
            while not self.isInterruptionRequested():
                t=time.monotonic()
                d=np.array(self.target)-pos
                pos+=d/max(1,np.linalg.norm(d)/4)
                ims=s.snap(pos)
                if self.hide:ims[0]=np.zeros_like(ims[0])
                xy=observe(ims[0])
                while True:
                    try:cmd=self.commands.get_nowait()
                    except queue.Empty:break
                    self.status.emit(cmd+'  →  '+p.command(cmd))
                goal=p.tick(xy)
                if not s.move(goal,p.speed):p.state='BLOCKED'
                self.frame=(ims,p.state,p.gap,p.speed,p.version)
                time.sleep(max(0,.04-(time.monotonic()-t)))
        except Exception as exc:
            traceback.print_exc()
            self.status.emit('仿真中止 '+str(exc))
        finally:
            if s:s.close()
class Window(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Edge   /   持续跟随 · MuJoCo')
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
        v.addWidget(W.QLabel('在主画面右侧桌面按住并拖动，移动带粉色杯沿的杯子。视野恢复后连续检测 3 帧再跟随。'))
        bar=W.QHBoxLayout();v.addLayout(bar)
        for cmd in ['跟随','慢一点','快一点','靠近一点','远一点','状态','暂停','继续','停止']:
            b=W.QPushButton(cmd);bar.addWidget(b)
            b.clicked.connect(lambda _,c=cmd:self.w.commands.put(c))
        box=W.QCheckBox('遮挡头摄');bar.addWidget(box)
        box.toggled.connect(lambda x:setattr(self.w,'hide',x))
        triggers=W.QHBoxLayout();v.addLayout(triggers)
        for cmd in ('跟随3秒','杯子移动后再跟随'):
            button=W.QPushButton(cmd);triggers.addWidget(button)
            button.clicked.connect(lambda _,c=cmd:self.w.commands.put(c))
        triggers.addWidget(W.QLabel('计时仅累计有效跟随的仿真时间'))
        self.edit=W.QLineEdit();self.edit.setPlaceholderText('输入指令并回车，例如  让右手跟着我的杯子移动')
        self.edit.returnPressed.connect(self.send)
        v.addWidget(self.edit)
        self.reply=W.QLabel('仅仿真  /  文字指令  /  Esc 停止跟随')
        v.addWidget(self.reply)
        self.w.status.connect(self.reply.setText)
        self.timer=C.QTimer(self);self.timer.timeout.connect(self.draw);self.timer.start(30)
        self.w.start()
    def send(self):
        self.w.commands.put(self.edit.text());self.edit.clear()
    def keyPressEvent(self,e):
        if e.key()==C.Qt.Key_Escape:self.w.commands.put('停止')
    def drag(self,e):
        if e.buttons()&C.Qt.LeftButton and e.y()>100:
            self.w.target=tuple(np.clip(plane(e.x()*960/736,e.y()*600/460),[395,-365],[490,-230]))
    def draw(self):
        item=self.w.frame
        if item is None:return
        ims,state,gap,speed,rev=item
        self.state.setText(f'EDGE    /    右手跟随      {state}        侧向偏移 {gap} mm      关节速度上限 ×{speed:.2f}      版本 {rev}')
        for a,im in zip(self.cams,ims):
            q=G.QImage(im.data,960,600,im.strides[0],G.QImage.Format_RGB888)
            a.setPixmap(G.QPixmap.fromImage(q).scaled(a.size()))
    def closeEvent(self,e):
        self.w.requestInterruption();self.w.wait();e.accept()
app=W.QApplication(sys.argv)
win=Window();win.show()
if '--test' in sys.argv:
    win.edit.setText('跟随');win.send()
    end=time.monotonic()+20
    def check():
        if 'RUNNING' in win.state.text():
            win.timer.stop();print('QT OK',win.state.text());win.close()
        elif time.monotonic()>end:
            print('QT FAIL',win.reply.text());win.close();app.exit(1)
    win.timer.timeout.connect(check)
sys.exit(app.exec_())
