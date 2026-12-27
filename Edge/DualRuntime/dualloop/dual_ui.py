"""Orin simulation window launched from CrowdDesk."""
import os,sys,time,random,fcntl,traceback
from PyQt5 import QtWidgets as W, QtCore as C, QtGui as G
from .bimanual import Brain,run,DATA,make,mj,np
from .bimanual_plan import ROOT

class Worker(C.QThread):
    status=C.pyqtSignal(str)
    phase=C.pyqtSignal(object)
    result=C.pyqtSignal(object)
    def run(self):
        try:
            with (ROOT/'worker.lock').open('a') as lock:
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:raise RuntimeError('仿真任务运行中，稍后重试')
                tag='gui-'+str(time.time_ns())
                os.environ.update(DUAL_REQ_LOG='dual_data/'+tag+'.jsonl',DUAL_STD_LOG='dualloop/dual_data/'+tag+'.native')
                self.status.emit('加载 Qwen3.5-9B 与 LoRA …')
                b=Brain()
                try:
                    def notify(r):
                        if 'pose' in r:self.phase.emit(r)
                        else:self.status.emit(r['plan']+'   ·   MuJoCo 验证中')
                    kind,seed,text,span,free,angle,novel,yaw,roll=self.request
                    if kind=='tidy':
                        from .tidy_gui import execute as tidy_execute
                        result=tidy_execute(b,text,seed,span,DATA/'gui',notify,rgb=novel=='rgb')
                    elif kind=='rod':
                        from .rod_gui import run as rod_run
                        result=rod_run(b,text,span,novel,notify)
                    elif kind=='geometry':
                        from .shape_run import run_shape
                        result=run_shape(b,seed,text,DATA/'gui',span,angle,notify,yaw,roll)
                    elif angle:
                        from .rgbd_run import visual_run
                        result=visual_run(b,seed,text,DATA/'gui',span,free,angle,novel,notify,yaw,roll)
                    else:
                        result=run(b,kind,seed,text,DATA/'gui',notify=notify,span=span,free=free)
                finally:b.close()
                self.result.emit(result)
        except Exception as e:
            traceback.print_exc()
            self.status.emit(str(e) or type(e).__name__)

class Desk(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('BrainDesk  ·  双臂协作仿真')
        self.setStyleSheet('QWidget{background:#101c2b;color:#dceaf6;font-size:16px} QPushButton,QLineEdit,QComboBox{padding:9px;background:#203849;border-radius:5px} QPushButton:disabled{color:#717d86} QPushButton#run{background:#71debf;color:#092322}')
        self.resize(1024,740)
        v=W.QVBoxLayout(self)
        self.kind=W.QComboBox()
        self.kind.addItems(['绿罐 + 蓝盒','双把手杆','抽屉收纳','未知物体 · 截面抓取','圆柱传递 · 左交右','六件整理 · RGB-D 对照','六件整理 · 纯 RGB 实验'])
        self.layoutSeed=W.QSpinBox()
        self.layoutSeed.setRange(0,99999)
        self.layoutSeed.setPrefix('种子 ')
        self.layoutSeed.setKeyboardTracking(False)
        self.layoutSeed.setValue(random.randrange(100000))
        self.offsetBox=W.QComboBox()
        for mm in (15,25,0):self.offsetBox.addItem(f'初始位置 ±{mm} mm' if mm else '标准位置',mm)
        self.tidyInfo=W.QLabel('目标区固定 · 允许中心偏差 45 mm')
        self.layoutSeed.valueChanged.connect(lambda _:self.reset(keep=True))
        self.offsetBox.currentIndexChanged.connect(lambda _:self.reset(keep=True))
        self.length=W.QComboBox()
        for mm in (390,370,350,330,310): self.length.addItem(f'圆柱 {mm} mm',mm)
        from .rod_visual_ui import FAULT
        self.policy=W.QComboBox()
        self.policy.addItems(['三摄视觉 · 45°','仿真接触对照','三摄长任务 · 递送后放下'])
        self.rodX=W.QComboBox()
        self.reach=W.QComboBox()
        for mm in (435,405,465):self.rodX.addItem(f'前向 X {mm} mm',mm)
        for mm in (60,120):self.reach.addItem(f'左手递送 {mm} mm',mm)
        self.goalLabel=W.QLabel('右手续运 60 mm · 桌面目标 ±30 mm')
        self.diameter=W.QComboBox()
        for mm in (49,46,52):self.diameter.addItem(f'直径 {mm} mm',mm/2)
        self.fault=W.QComboBox()
        for name,key in FAULT:self.fault.addItem(name,key)
        self.miss=W.QCheckBox('模拟右手未闭合')
        self.shuffle=W.QPushButton('随机位置')
        self.seed=21
        self.wide=W.QCheckBox('±80 mm')
        self.free=W.QCheckBox('自主选手')
        self.free.setToolTip('不提供可用手侧组合，让千问根据物体左右位置分配手臂。执行前仍会校验。')
        self.wide.toggled.connect(lambda: self.reset(keep=True))
        self.angle=W.QComboBox()
        for a in [45,30,60,90]:
            self.angle.addItem('三摄 · '+('独立俯视 90°' if a==90 else f'头部 {a}°'),a)
        self.yaw=W.QSpinBox()
        self.roll=W.QSpinBox()
        for widget,name in [(self.yaw,'偏航 '),(self.roll,'滚转 ')]:
            widget.setRange(-20,20)
            widget.setPrefix(name)
            widget.setSuffix('°')
        self.novel=W.QCheckBox('新几何体')
        self.compound=W.QCheckBox('T 块 + 线轴')
        self.compound.toggled.connect(lambda:self.reset())
        self.novel.toggled.connect(lambda: self.reset())
        self.cameraStrip=W.QLabel()
        self.cameraStrip.setAlignment(C.Qt.AlignCenter)
        self.info=W.QLabel()
        self.view=W.QLabel()
        self.view.setAlignment(C.Qt.AlignCenter)
        self.view.setMinimumSize(640,360)
        self.view.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Ignored)
        self.prompt=W.QLineEdit()
        self.prompt.setMaxLength(100)
        self.go=W.QPushButton('规划并仿真')
        self.go.setObjectName('run')
        self.play=W.QPushButton('重新播放')
        self.status=W.QLabel()
        self.status.setWordWrap(True)
        self.dag=W.QLabel()
        self.timer=C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.job=Worker(self)
        self.job.status.connect(self.status.setText)
        self.job.phase.connect(self.phase)
        self.job.result.connect(self.result)
        self.job.finished.connect(self.unlock)
        self.rr=None
        for widgets in [[W.QLabel('双臂协作   /   仅仿真'),self.kind,self.shuffle,self.wide,self.free,self.info],[self.angle,self.yaw,self.roll,self.novel,self.compound,self.length,self.policy,self.diameter,self.fault,self.miss],[self.rodX,self.reach,self.goalLabel],[self.layoutSeed,self.offsetBox,self.tidyInfo],[self.view],[self.cameraStrip],[self.dag],[self.prompt,self.go,self.play],[self.status]]:
            h=W.QHBoxLayout()
            for a in widgets:h.addWidget(a)
            v.addLayout(h,int(self.view in widgets))
        self.shuffle.clicked.connect(self.randomize)
        self.kind.currentIndexChanged.connect(self.reset)
        for selector in (self.length,self.diameter,self.fault,self.rodX,self.reach):
            selector.currentIndexChanged.connect(lambda _:self.reset(keep=True))
        self.policy.currentIndexChanged.connect(self.reset)
        self.miss.toggled.connect(lambda _:self.reset(keep=True))
        self.go.clicked.connect(self.execute)
        self.play.clicked.connect(self.replay)
        self.prompt.returnPressed.connect(self.execute)
        self.reset()
    def randomize(self):
        if self.mode=='tidy':
            if not self.offsetBox.currentData():
                with C.QSignalBlocker(self.offsetBox):self.offsetBox.setCurrentIndex(0)
            self.layoutSeed.setValue((self.layoutSeed.value()+random.randrange(1,100000))%100000)
            return
        self.seed=random.randrange(100000)
        self.reset(keep=True)
    def reset(self,index=None,keep=False):
        self.timer.stop()
        if self.rr:self.rr.close()
        i=self.kind.currentIndex()
        self.status.setToolTip('')
        self.rgb=i==6
        self.mode=['pair','bar','drawer','geometry','rod','tidy','tidy'][i]
        rod=self.mode=='rod'
        tidy=self.mode=='tidy'
        for a in (self.layoutSeed,self.offsetBox,self.tidyInfo):a.setVisible(tidy)
        if tidy:
            self.seed=self.layoutSeed.value()
            i=0
        for widget in (self.length,self.policy,self.diameter,self.fault,self.miss):widget.setVisible(rod)
        for widget in (self.angle,self.yaw,self.roll,self.novel,self.compound):widget.setVisible(not rod and not tidy)
        self.checkpoints=[]
        self.optical=rod and self.policy.currentIndex()!=1
        self.long=rod and self.policy.currentIndex()==2
        for a in (self.rodX,self.reach,self.goalLabel):a.setVisible(self.long)
        self.go.setEnabled(True)
        for a in (self.diameter,self.fault):a.setVisible(self.optical)
        self.miss.setVisible(rod and not self.optical)
        for a in (self.shuffle,self.wide,self.free):a.setVisible(not rod)
        if tidy:
            self.wide.hide()
            self.free.hide()
        if rod:i=1
        if self.mode=='geometry':i=0
        self.shuffle.setEnabled(i==0)
        self.wide.setEnabled(i==0)
        self.free.setEnabled(i==0)
        self.angle.setEnabled(i==0)
        self.novel.setEnabled(i==0 and not self.compound.isChecked())
        self.shape='compound' if self.compound.isChecked() else self.novel.isChecked()
        for widget in (self.compound,self.yaw,self.roll):widget.setEnabled(i==0)
        self.cameraStrip.clear()
        self.span=80 if self.wide.isChecked() and i==0 else 30
        if not keep:self.prompt.setText(['同时抓起绿罐和蓝盒','把杆从左手传给右手','把绿罐收入抽屉再关上'][i])
        if tidy:
            from .tidy import setup
            from .tidy_gui import PROMPT
            self.span=self.offsetBox.currentData()
            if not keep:self.prompt.setText(PROMPT)
            try:self.w=setup(self.seed,2,span=self.span,rgb=self.rgb)
            except (RuntimeError,ValueError) as exc:
                self.rr=None
                self.view.clear()
                self.go.setEnabled(False)
                self.play.setEnabled(False)
                self.dag.clear()
                self.status.setText('初始布局无法规划，请重新随机。'+str(exc))
                return
        elif rod:
            from .rod_handoff import ready
            self.span=self.length.currentData()
            self.rx=self.rodX.currentData() if self.long else 435
            self.ry=self.reach.currentData() if self.long else 60
            try:self.w=ready(self.span,self.diameter.currentData() if self.optical else 24.5,self.rx,self.ry)
            except (RuntimeError,ValueError) as exc:
                self.rr=None
                self.view.clear()
                self.go.setEnabled(False)
                self.play.setEnabled(False)
                self.dag.clear()
                self.status.setText('该组合无法规划，请更换位置或尺寸。'+str(exc))
                return
            o='单根圆柱'
            if not keep:self.prompt.setText('左手把圆柱递给右手，右手移到右侧桌面放下' if self.long else '左手把圆柱递给右手')
        elif self.mode=='geometry':
            from .shape_scene import create
            for widget in (self.novel,self.compound,self.free):widget.setEnabled(False)
            self.w,_=create(self.seed,self.span)
            if not keep:self.prompt.setText('两件都拿起来')
        elif not i and self.shape:
            from .rgbd_eval import setup
            self.w=setup(self.seed,self.shape,self.span)
            o='圆头棒 + 长块'
            if not keep:self.prompt.setText('两件都拿起来')
        else:self.w,o,s=make(self.mode,self.seed,self.span)
        if not i:o='待三摄观测'
        self.info.setText(o+('  ·  种子 '+str(self.seed)+'  ·  ±'+str(self.span)+' mm' if not i else '  ·  固定工装'))
        self.dag.setText(['可用指令   提起蓝盒 / 先抓绿罐再提蓝盒 / 两件都拿起来','可用指令   两只手一起抬杆 / 左手先抓稳杆再让右手协助 / 把杆从左手递给右手','左手开屉，右手放入，左手关屉'][i])
        if not i and self.shape:self.dag.setText('动作代号   罐 = 圆头棒 / 盒 = 平顶长块。试试“两件都拿起来”')
        if not i and self.shape=='compound':self.dag.setText('动作代号   罐 = 线轴 / 盒 = T 块。试试“两件都拿起来”')
        if self.mode=='geometry':self.dag.setText('无需物品名称  ·  两件都拿起来 / 提起左边的物体 / 先提右边再提左边')
        self.status.setText('按机器人自身左右分配。下方采集图从左至右为头部、左腕、右腕。每次从初始布局启动。')
        if rod:
            self.dag.setText('左手提起 → 横移递送 → 确认双手持物 → 左手撤出 → 右手继续搬运')
            self.status.setText('固定位置 · 三摄阶段采样 · 头部 / 左腕 / 右腕。直径 46 mm 可能在松手后掉落。' if self.optical else '仿真接触对照 · 直径 49 mm · 原版轨迹，无往返试探。')
        if self.long:
            self.info.setText('圆柱 · 已知初始位姿')
            self.dag.setText('取物 → 递送 → 右手试提 → 换手 → 续运 → 纠偏 → 放下 → 静止复核')
            self.status.setText('头部 45° / 左腕 / 右腕  ·  目标中心 ('+str(self.rx)+', −60) mm  ·  红圈表示落点容差')
        if tidy:
            self.info.setText('4 短柱 + 2 长杆')
            self.dag.setText('双手并行整理两对短柱 → 右递左 → 左递右 → 六件落点复核')
            self.status.setText('点击随机位置换布局，输入相同种子和范围可复现。红圈为目标区。已知初始坐标，交接由三摄复核。')
        if self.rgb:
            self.info.setText('RGB  ·  DAG  ·  64 步双缓冲')
            self.status.setText('纯彩色图实验 · 固定扫描起姿，已标定桌面，仅支持横放圆柱。落点评分独立于控制。')
        self.play.setEnabled(False)
        self.initial=self.w.d.qpos.copy()
        self.w.m.vis.global_.offwidth=960
        self.w.m.vis.global_.offheight=540
        self.rr=mj.Renderer(self.w.m,height=540,width=960)
        self.cam=mj.MjvCamera()
        mj.mjv_defaultCamera(self.cam)
        self.cam.lookat[:]=[.40,0,-.10]
        self.cam.distance=1.08
        self.cam.azimuth=180
        self.cam.elevation=-39 if self.w.drawer else -28
        if tidy:
            self.cam.lookat[:]=[.49,0,-.12]
            self.cam.distance=1.27
            self.cam.elevation=-54
        self.draw(self.initial)
    def draw(self,q):
        self.w.d.qpos[:]=q
        mj.mj_forward(self.w.m,self.w.d)
        self.rr.update_scene(self.w.d,camera=self.cam)
        if self.mode=='tidy':
            from .tidy_gui import rings
            rings(self.rr.scene,self.w.goals)
        if self.long:
            scene=self.rr.scene
            for t in np.linspace(0,2*np.pi,36,endpoint=False):
                if scene.ngeom>=scene.maxgeom:break
                pos=np.array([self.rx*.001+.03*np.cos(t),-.06+.03*np.sin(t),-.234])
                mj.mjv_initGeom(scene.geoms[scene.ngeom],mj.mjtGeom.mjGEOM_SPHERE,np.array([.002,.002,.002]),pos,np.eye(3).flatten(),np.array([1.,.15,.16,1.],np.float32))
                scene.ngeom+=1
        im=np.ascontiguousarray(self.rr.render())
        self.view.setPixmap(G.QPixmap.fromImage(G.QImage(im.data,960,540,2880,G.QImage.Format_RGB888)).scaled(self.view.size(),C.Qt.KeepAspectRatio,C.Qt.SmoothTransformation))
    def execute(self):
        if not self.go.isEnabled() or self.job.isRunning() or not self.prompt.text().strip():return
        self.timer.stop()
        self.draw(self.initial)
        for a in (self.shuffle,self.kind,self.go,self.prompt,self.play,self.wide,self.free,self.angle,self.novel,self.compound,self.yaw,self.roll,self.length,self.policy,self.diameter,self.fault,self.miss,self.rodX,self.reach,self.layoutSeed,self.offsetBox):a.setEnabled(False)
        self.dag.setText('等待模型生成计划')
        self.cameraStrip.clear()
        self.job.request=(self.mode,self.seed,self.prompt.text().strip(),self.span,self.mode=='pair' and self.free.isChecked(),self.angle.currentData() if self.mode in ('pair','geometry') else 0,(self.diameter.currentData(),self.fault.currentData(),self.rx,self.ry,self.long) if self.optical else self.miss.isChecked() if self.mode=='rod' else 'rgb' if self.rgb else self.mode=='pair' and self.shape,self.yaw.value(),self.roll.value())
        self.job.start()
    def unlock(self):
        for a in (self.kind,self.go,self.prompt,self.length,self.policy,self.diameter,self.fault,self.miss,self.rodX,self.reach,self.layoutSeed,self.offsetBox):a.setEnabled(True)
        for widget in (self.shuffle,self.wide,self.free,self.angle,self.novel,self.compound,self.yaw,self.roll):widget.setEnabled(self.mode=='pair')
        if self.mode=='tidy':self.shuffle.setEnabled(True)
        if self.mode=='geometry':
            for widget in (self.shuffle,self.wide,self.angle,self.yaw,self.roll):widget.setEnabled(True)
        if self.compound.isChecked():self.novel.setEnabled(False)
    def phase(self,item):
        if 'pose' in item:
            self.draw(item['pose'])
            self.status.setText('三摄检查中    头部   /   左腕   /   右腕')
        if item.get('image'):self.cameraStrip.setPixmap(G.QPixmap(item['image']).scaledToHeight(116,C.Qt.SmoothTransformation))
        self.dag.setText(item['caption'])
    def result(self,r):
        if self.optical:
            self.checkpoints=[(e['frame'],dict(image=str(DATA/'gui'/r['run']/(e['stage']+'.jpg')),caption=e['caption'])) for e in r['events']]
        image=DATA/'gui'/r['run']/'rgb.jpg'
        if image.exists():
            self.cameraStrip.setPixmap(G.QPixmap(str(image)).scaledToHeight(116,C.Qt.SmoothTransformation))
        self.dag.setText('千问   '+r['raw']+'     DAG   '+' → '.join(x['id'] for x in r.get('dag',[])))
        if r.get('objects'):
            parts=[]
            for j,(side,o) in enumerate(zip('左右',r['objects'])):
                p=r['attempts'][-1]['selected'][j] if r.get('attempts') else o['candidates'][0]
                dims='×'.join(str(round(x)) for x in o['size'])
                parts.append(f"{side} {dims} mm  抓点宽 {p['local_mm']:.1f} mm  偏移 {p['along']:+.1f} mm")
            self.dag.setText(r['raw']+'  预演 '+str(len(r.get('attempts',[])))+' 次   '+'   |   '.join(parts))
        self.status.setText(('通过' if r['ok'] else '中止  '+r.get('error',''))+f"    ·    推理 {r['infer_s']} s    ·    仿真 {r['sim_s']} s    ·    记录 {r['run']}")
        if self.optical:
            self.dag.setText('千问 · '+r['raw']+'    左手提起 → 递送 → 右手试探 → 独持 → 横移')
            if r['ok'] and not r['score']:self.status.setText('视觉放行，但仿真评分未通过 · '+r['run'])
            else:self.status.setText(self.status.text()+'   ·   三摄视觉')
        if self.long:
            self.dag.setText('千问 · '+r['raw']+'    左手递送 → 右手试提 → 续运 → 放下 → 复核')
            detail='  ·  仿真评分'+('通过' if r['score'] else '未通过')
            if any(e['stage']=='placed' for e in r['events']):detail+=f"  ·  落点偏差 {r['landing_mm']:.1f} mm"
            self.status.setText(self.status.text()+detail)
        if self.mode=='tidy':
            self.checkpoints=[(p['frame'],p) for p in r['points']]
            v=r['verdict']
            count=sum(o['ok'] for o in v.values())
            worst=max((o['dist'] for o in v.values()),default=float('nan'))
            summary=f"种子 {r['seed']}  ·  最大偏差 {worst:.1f} mm  ·  仿真 {r['sim_s']} s  ·  记录 {r['run']}"
            if r.get('error'):
                self.status.setText('中止，未完成全桌验收 · '+r['error']+'  ·  种子 '+str(r['seed'])+'  ·  '+r['run'])
            else:self.status.setText(f'整理达标 {count}/6  ·  '+summary)
            if r.get('repairs'):
                n=sum(e['status']=='verified' for e in r['repairs'])
                self.status.setText(self.status.text()+f"  ·  修补步骤通过 {n}/{len(r['repairs'])}")
            self.status.setToolTip('   '.join(f"{k}  {o['dist']} mm" for k,o in v.items()))
        else:self.status.setToolTip('')
        with np.load(DATA/'gui'/r['run']/'replay.npz') as f:self.frames=f['q']
        self.play.setEnabled(True)
        self.replay()
    def replay(self):
        self.n=0
        self.check_index=0
        if self.optical or self.mode=='tidy':self.cameraStrip.clear()
        self.timer.start(40)
    def tick(self):
        self.draw(self.frames[self.n])
        while self.check_index<len(self.checkpoints) and self.checkpoints[self.check_index][0]<=self.n:
            self.phase(self.checkpoints[self.check_index][1])
            self.check_index+=1
        self.n+=1
        if self.n>=len(self.frames):self.timer.stop()
    def closeEvent(self,e):
        if self.job.isRunning():
            self.status.setText('等待本次仿真结束后关闭')
            e.ignore()
            return
        self.timer.stop()
        if self.rr:self.rr.close()
        e.accept()
if __name__=='__main__':
    a=W.QApplication(sys.argv)
    d=Desk()
    if '--edge-grasp' in sys.argv:
        d.policy.setCurrentIndex(2)
        d.kind.setCurrentIndex(6)
        d.setWindowTitle('Edge · 台面整理与双臂交接仿真')
    d.show()
    sys.exit(a.exec_())
