from runtime40 import UI
from PyQt5.QtWidgets import *
from PyQt5.QtCore import Qt,QProcess,QTimer
from pathlib import Path
import json,sys,statistics as st,csv,tempfile
home=Path(__file__).resolve().parent
base=home/'release40'
cases={'short':'20 段短动作','kitchen':'四阶段厨房','belt':'传送带分拣','interrupt':'动态改令','cuda':'CUDA 数据预取','space':'工位生命周期'}
notes=['固定 20 段动作，千问匹配技能名称。两组使用相同的预设轨迹。','冰箱和桌面分属两个工位。开门、桌面抓取、搬运、关门。','合成 30 Hz RGB 移动目标。500 ms 提前窗口，只测判决。','每轮随机改令 5 次。已启动的旧推理丢弃结果，不抢占。','20 帧复制与 RGB 归一化。统计设备缓冲区和 40 批中位数，不含分配与主机内存。','分别加载两套仿真工位，测进程峰值与切换成本。只做单步和恢复检查。']
class Bench(QWidget):
 def __init__(self):
  super().__init__();self.dirs={};self.running=False
  v=QVBoxLayout(self);h=QHBoxLayout();v.addLayout(h)
  self.sc=QComboBox();self.sc.addItems(cases.values());h.addWidget(self.sc)
  self.src=QComboBox();self.src.addItems(['随版本实测','本次重测']);h.addWidget(self.src)
  self.d=QSpinBox();self.d.setRange(0,2000);self.d.setValue(200);self.d.setPrefix('时限 ');self.d.setSuffix(' ms');h.addWidget(self.d)
  self.run=QPushButton('启动对照实验');h.addWidget(self.run)
  self.stop=QPushButton('停止实验');h.addWidget(self.stop);self.stop.setEnabled(False)
  self.note=QLabel();v.addWidget(self.note)
  self.report=QTextBrowser();v.addWidget(self.report,2)
  self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMaximumBlockCount(90);v.addWidget(self.log,1)
  self.log.appendPlainText('重测会启动隔离进程。前四项需要本地千问服务，结果不会覆盖随版本数据。')
  self.p=QProcess(self);self.p.setProcessChannelMode(QProcess.MergedChannels)
  self.p.readyReadStandardOutput.connect(self.output);self.p.finished.connect(self.finished)
  self.run.clicked.connect(self.start);self.stop.clicked.connect(self.cancel)
  self.d.valueChanged.connect(self.refresh);self.sc.currentIndexChanged.connect(self.refresh);self.src.currentIndexChanged.connect(self.refresh);self.refresh()
 def output(self):
  self.log.appendPlainText(bytes(self.p.readAllStandardOutput()).decode(errors='replace').strip())
 def start(self):
  if self.running:return
  self.result=Path(tempfile.mkdtemp(prefix='eh40-',dir=str(base)))
  self.running=True;self.aborted=False;self.stop.setEnabled(True)
  self.sc.setEnabled(False);self.run.setEnabled(False)
  self.log.appendPlainText('正在运行 '+self.sc.currentText()+'　'+str(self.result))
  self.p.setWorkingDirectory(str(home.parent))
  self.p.start('/usr/bin/setsid',['/bin/bash','rc365/bench40.sh',self.key(),str(self.result)])
 def cancel(self):
  import os,signal
  self.aborted=True
  pid=int(self.p.processId())
  if pid>1:
   try:os.killpg(pid,signal.SIGTERM)
   except ProcessLookupError:self.p.terminate()
 def finished(self,code,status):
  self.output();self.running=False;self.stop.setEnabled(False);self.sc.setEnabled(True);self.run.setEnabled(True)
  if code or self.aborted:self.log.appendPlainText('已停止或执行失败，保留上次结果。');return
  self.dirs[self.key()]=self.result;self.src.setCurrentIndex(1);self.refresh();self.log.appendPlainText('完成 · '+str(self.result))
 def key(self):return list(cases)[self.sc.currentIndex()]
 def refresh(self):
  t=self.key();p=base if not self.src.currentIndex() else self.dirs.get(t)
  self.note.setText(notes[self.sc.currentIndex()]);self.d.setEnabled(t in ['belt','interrupt'])
  if not p:self.report.setText('该场景尚未重测。');return
  try:self.render(t,p)
  except Exception as e:self.report.setText('数据不完整 '+str(e))
 def render(self,t,p):
  rows=[];foot=''
  if t=='cuda':
   data=list(csv.reader((p/'pre4.csv').open()))
   headers=['策略','批次','设备缓冲区','中位数']
   for n,label in [(20,'逐帧独占'),(1,'单缓冲复用'),(2,'双缓冲异步')]:
    r=[float(x[4]) for x in data if int(x[1])==n]
    rows.append([label,len(r),f'{n*6480000/1048576:.2f} MiB',f'{st.median(r):.3f} ms'])
   foot='与单缓冲比较可看出预取的增量。该数字不代表整机显存或端到端耗时。'
  elif t=='space':
   headers=['策略','峰值 RSS','耗时','快照']
   for name,label in [('resident','同时驻留'),('swap','按阶段换入')]:
    r=json.loads((p/(name+'.4log')).read_text().splitlines()[-1])
    rows.append([label,f'{r["peak"]:.1f} MiB',f'{r["seconds"]:.2f} s',str(r['checkpoint'])+' B'])
   foot='工位换入优先节省内存，会增加加载时间。'
  else:
   live=t in ['short','kitchen']
   headers=['策略','轮次','平均总时长','累计等待 / 轮','标签匹配','采样峰值 RSS'] if live else ['策略','轮次','平均总时长','平均等待','按时且正确','废弃推理']
   data=[json.loads(x) for x in (p/'predict4.jsonl').read_text().splitlines()]
   times=[]
   for a in [0,1]:
    runs=[z for z in data if z['scene']==t and z['ahead']==a]
    rr=[r for x in runs for r in x['rows']];times.append(st.mean(x['wall'] for x in runs))
    row=[['串行','提前规划'][a],len(runs),f'{times[-1]:.3f} s']
    if live:row.extend([f'{sum(r["gap"] for r in rr)/len(runs):.3f} s',f'{sum(r["correct"] for r in rr)}/{len(rr)}',f'{max(x["rss"] for x in runs):.1f} MiB'])
    else:row.extend([f'{st.mean(r["wait_ms"] for r in rr):.2f} ms',f'{sum(r["match"] and r["wait_ms"]<=self.d.value() for r in rr)}/{len(rr)}',str(sum(bool(r['obsolete']) for r in rr))+' 次'])
    rows.append(row)
   foot=f'总时长变化 {(times[1]/times[0]-1)*100:+.2f}%　'+('RSS 不含独立模型服务。' if live else '调整时限只重算日志，不会重新推理。')
  def line(r):return '<tr>'+''.join('<td style="background-color:#193a48">'+str(v)+'</td>' for v in r)+'</tr>'
  self.report.setHtml('<h2>'+self.sc.currentText()+'　·　'+self.src.currentText()+'</h2><table width="100%" cellspacing="4" cellpadding="12">'+line(headers)+''.join(map(line,rows))+'</table><h3 style="color:#91e6cc">'+foot+'</h3>')
class Studio(QTabWidget):
 def __init__(self):
  super().__init__();self.setWindowTitle('EdgeHarness 4.0 · 预测调度实验版')
  self.setStyleSheet('QWidget{background:#102432;color:#edf7fc;font:16px "Noto Sans CJK SC"} QTabBar::tab,QComboBox,QSpinBox,QPushButton{background:#214557;padding:10px;border-radius:5px;margin:2px} QTabBar::tab:selected,QPushButton:hover{background:#087769} QPushButton:disabled,QTabBar::tab:disabled{color:#839da8} QTextBrowser,QPlainTextEdit{background:#0b1d27;padding:12px;border:0}')
  self.rt=UI();self.b=Bench();self.k=None
  self.addTab(self.rt,'01   多模型调度与连续指令');self.addTab(self.b,'02   预测调度 · 六项对照');self.addTab(QWidget(),'03   Marvin 厨房操作')
  self.currentChanged.connect(self.enter);self.clock=QTimer(self);self.clock.timeout.connect(self.guard);self.clock.start(100)
 def enter(self,i):
  if i==2 and not self.k:
   from kitchen40 import Window
   self.k=Window();QVBoxLayout(self.widget(2)).addWidget(self.k)
  self.guard()
 def guard(self):
  busy=self.b.running or self.rt.stage=='busy' or (self.k and self.k.busy)
  for i in range(3):self.setTabEnabled(i,not busy or self.currentIndex()==i)
 def closeEvent(self,e):
  if self.b.running:self.b.cancel();self.b.p.waitForFinished(3000)
  if self.k:self.k.close()
  self.rt.close();e.accept()
app=QApplication(sys.argv);u=Studio();u.resize(1280,860);u.show()
if '--check' in sys.argv:
 def smoke():
  if u.rt.stage=='busy':QTimer.singleShot(200,smoke);return
  u.setCurrentIndex(1)
  for i in range(6):
   u.b.sc.setCurrentIndex(i);print('CHECK',u.b.report.toPlainText()[:150],flush=True)
  u.b.sc.setCurrentIndex(3);u.grab().save('/dev/shm/qt40.png')
  u.b.sc.setCurrentIndex(4);u.b.start()
  def finish():
   if u.b.running:QTimer.singleShot(200,finish);return
   print('RETEST',u.b.report.toPlainText(),flush=True);u.setCurrentIndex(2)
   def done():
    if u.k.busy:QTimer.singleShot(300,done);return
    print('KITCHEN',u.k.status.text(),flush=True);u.close()
   QTimer.singleShot(300,done)
  QTimer.singleShot(300,finish)
 QTimer.singleShot(500,smoke)
sys.exit(app.exec_())
