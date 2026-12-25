from protocol32 import *
from PyQt5.QtCore import Qt,QThread,pyqtSignal
from PyQt5.QtGui import QImage,QPixmap
from PyQt5.QtWidgets import QWidget,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QComboBox,QPlainTextEdit,QLineEdit
import queue,tempfile,re,traceback

class Loop(QThread):
    frame=pyqtSignal(object)
    log=pyqtSignal(str)
    status=pyqtSignal(str)
    decision=pyqtSignal(str)
    ready=pyqtSignal()
    def __init__(self,engine):
        super().__init__()
        self.engine=engine
        self.q=queue.Queue()
        self.v=None
    def paint(self):
        im=np.ascontiguousarray(self.v.render(0))
        self.frame.emit(QImage(im.data,800,540,2400,QImage.Format_RGB888).copy())
    def run(self):
        with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
            self.img=Path(tmp)/'frame.jpg'
            while True:
                cmd=self.q.get()
                if cmd is None:break
                try:self.execute(*cmd)
                except Exception as e:
                    traceback.print_exc()
                    self.log.emit('已停止 · '+str(e))
                self.ready.emit()
            if self.v:self.v.close()
    def execute(self,kind,seed,task,mode,fix,left):
        if kind=='reset':
            if self.v:self.v.close()
            self.v=None
            self.r=Room(spec(seed))
            self.v=View(self.r)
            self.carry=None
            self.hist=[]
            self.bad=False
            self.decision.emit('等待千问判决')
            self.paint()
            self.log.emit(f'布局 {seed} 已就绪 · 摩擦系数 {self.r.cfg["mu"]:.2f}')
            self.observe()
            return
        if self.bad:raise ValueError('物理动作未通过复核，请重置布局')
        dest=[]
        for n in NAMES:
            m=re.search(n+r'[^，,。；;ABD]*([ABD])',task.upper())
            if not m:raise ValueError('请按示例指定咖啡、麦片、茶叶各自的 A/B/D 位置')
            dest.append(m[1])
        if len(set(dest))!=3:raise ValueError('每个位置只能放一件物品')
        self.log.emit(task)
        for _ in range(8):
            state,loc,obs,sensors=self.observe()
            pending=[x for i,x in enumerate('CMT') if loc[i]!=dest[i]]
            if any(x in 'ABD' and x!=dest[i] for i,x in enumerate(loc)):
                raise ValueError('已收纳物品与新目标冲突，本实验不支持从槽内重新取出')
            valid=['pull'] if state[0]=='closed' else [dest[self.carry.item]] if self.carry else pending or ['done']
            state.append('yes' if valid==['done'] else 'no')
            self.decision.emit('千问推理中…')
            self.engine.server()
            msg=task+'。已执行成功 '+str(self.hist)+'。传感器(1/2/3为待整理区) '+json.dumps(sensors)
            Image.fromarray(self.v.render(0)).resize((448,302)).save(self.img,quality=92)
            ans,ms,t=ask(self.img,msg,mode)
            parts=ans.split('|')
            op=rev.get(parts[-1],parts[-1])
            self.decision.emit(ans+f'  ·  {ms} ms')
            self.log.emit(f'千问 {ans}\n参考 {"|".join(state)} · 可选 {"/".join(labels[x] for x in valid)}\nPrefill {t["prompt_ms"]:.0f} ms   Decode {t["predicted_ms"]:.0f} ms   {t["predicted_n"]} tokens')
            if self.pause or self.isInterruptionRequested():break
            if valid==['done']:
                self.log.emit('物理复核完成，停止执行'+(' · 模型判决不一致' if op!='done' or parts[:-1]!=state else ''))
                return
            if op not in valid or parts[:-1]!=state:
                if not fix:
                    self.log.emit('判决不一致，已拦截。可切换纠错模式继续。')
                    return
                if op not in valid:op=valid[0]
                self.log.emit('Harness 已按物理状态纠正判决')
            self.log.emit('执行 '+labels[op]+(' · 左手' if left and op=='pull' else ' · 双手'))
            self.motion(op,obs,left)
            self.hist.append(op)
            self.observe()
            if self.pause or self.isInterruptionRequested():break
            if kind=='step':return
        self.log.emit('已暂停，保留现场')
    def observe(self):
        r=self.r
        obs,_=self.v.observe()
        held=[i for i in range(3) if len(r.touch(i))==2 and r.xyz(i)[2]>.06]
        if held!=([self.carry.item] if self.carry else []):raise ValueError('夹持接触丢失')
        hand='CMT'[held[0]] if held else 'empty'
        loc=['H' if i in held else 'ABD123'[station(r.xyz(i)[1])] for i in range(3)]
        sensors=dict(drawer_mm=round(r.opening*1000),contacts={x:sorted(r.touch(i)) for i,x in enumerate('CMT')},camera={x:'ABD123'[station(obs[i][1])] for i,x in enumerate('CMT') if i in obs and not r.touch(i)})
        self.status.emit(f'抽屉 {r.opening*1000:.0f} mm　手持 {hand}　'+'　'.join(n+' '+x for n,x in zip(NAMES,loc)))
        return ['open' if abs(r.opening-PULL)<.017 else 'closed',hand],loc,obs,sensors
    def motion(self,op,obs,left):
        r=self.r
        seen=set()
        if op=='pull':
            a=Pull(r)
            r.path=r.default_path.copy()
            if left:r.path[:,7:]=r.path[0,7:]
        elif not self.carry:
            i='CMT'.index(op)
            if i not in obs:raise ValueError('视觉未检出目标')
            self.carry=a=Carry(r,i,obs[i][1],0)
        else:
            a=self.carry
            dst='ABD'.index(op)
            a.to=destination(r,dst)
            a.dst=dst
            a.level=LEVEL if dst==2 else 0
            for j in range(6,len(a.phases)):
                end,l,y,z,p=a.phases[j]
                a.phases[j]=(end,l,a.to,a.level if j in (7,8) else z,p)
            self.carry=None
        self.bad=True
        while a.i<(1080 if self.carry else 2400):
            a.tick()
            if op=='pull':seen.update(r.touch(3))
            if a.i%40==0:self.paint()
        self.paint()
        ok=a.both and a.min_z>.215 if self.carry else a.result()['ok']
        if op=='pull' and left:ok=ok and seen=={'l'}
        if not ok:raise ValueError('动作物理复核失败，请重置')
        self.bad=False
        self.log.emit('动作通过物理复核')

class Panel(QWidget):
    def __init__(self,engine):
        super().__init__()
        self.worker=None
        self.seed=0
        self.loop=Loop(engine)
        v=QVBoxLayout(self)
        def row():
            h=QHBoxLayout();v.addLayout(h);return h
        h=row()
        def combo(items):
            c=QComboBox();c.addItems(items);h.addWidget(c);return c
        self.mode=combo(['图像＋传感器 · 中文动作','图像＋传感器 · 短码','仅传感器 · 中文动作'])
        self.fix=combo(['Harness 纠错继续','原始判决 · 错误即停'])
        self.arm=combo(['双手拉抽屉','左手拉抽屉 · 实验'])
        h=row()
        self.screen=QLabel();self.screen.setMinimumSize(480,324);self.screen.setAlignment(Qt.AlignCenter)
        h.addWidget(self.screen,3)
        self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMaximumBlockCount(300)
        h.addWidget(self.log,2)
        self.status=QLabel();v.addWidget(self.status)
        self.decision=QLabel();self.decision.setObjectName('metric');v.addWidget(self.decision)
        self.task=QLineEdit('清理桌面，咖啡放入A，麦片放入B，茶叶放入D')
        v.addWidget(QLabel('A 左槽　B 右槽　D 抽屉　｜　1–3 桌面　H 手持　｜　可交换指令中的 A、B、D'))
        v.addWidget(self.task)
        h=row()
        self.controls=[self.mode,self.fix,self.arm,self.task]
        for title,k in [('重置同布局','reset'),('随机布局','random'),('单步判决','step'),('连续执行','auto'),('暂停','pause')]:
            b=QPushButton(title);h.addWidget(b);b.clicked.connect(lambda _,k=k:self.submit(k))
            if k=='pause':self.stop=b
            else:self.controls.append(b)
            if k=='auto':b.setObjectName('go')
        self.task.returnPressed.connect(lambda:self.submit('auto'))
        self.loop.log.connect(self.log.appendPlainText)
        self.loop.status.connect(self.status.setText)
        self.loop.decision.connect(self.decision.setText)
        self.loop.frame.connect(self.draw)
        self.loop.ready.connect(self.release)
        self.loop.start()
        self.submit('reset')
    def draw(self,im):
        self.screen.setPixmap(QPixmap.fromImage(im).scaled(self.screen.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def submit(self,k):
        if k=='pause':
            self.loop.pause=True
            self.log.appendPlainText('将在当前判决或动作结束后暂停')
            return
        if self.worker:return
        if k=='random':self.seed=random.randrange(1,10000);k='reset'
        self.loop.pause=False
        self.worker=self.loop
        for b in self.controls:b.setEnabled(False)
        self.stop.setEnabled(k!='reset')
        self.loop.q.put((k,self.seed,self.task.text(),self.mode.currentIndex(),self.fix.currentIndex()==0,self.arm.currentIndex()==1))
    def release(self):
        self.worker=None
        self.stop.setEnabled(False)
        for b in self.controls:b.setEnabled(True)
    def shutdown(self):
        self.loop.q.put(None)
        self.loop.wait()

