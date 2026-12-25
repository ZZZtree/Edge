"""Inspect saved paired measurements independently of the live runner."""
import csv,json,math
from pathlib import Path
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPainter,QPen,QColor
from PyQt5.QtWidgets import QDialog,QWidget,QVBoxLayout,QLabel,QComboBox,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView
NAMES={'stack':'堆叠侧夹','bottle':'瓶盖承托','dual':'双手协作','full':'完整收纳','drawer':'抽屉收纳'}
LABELS=dict(b='直接推理',g='视觉优化与整段',h='1.6 固定分块',c='前缀复用与大块',r='1.7 分块与复用',m='1.7 加并行预测')
FIELDS=[('视觉按时率','ontime_pct','%'),('控制回调间隔 P99','control_gap_p99_ms','ms'),('前缀命中','hits','次'),('命中首 token','hot_ms','ms'),('预填充让行','pf_yields','次'),('解码让行','decode_yields','次'),('预测线程','workers','个'),('任务用时','wall_s','s'),('视觉延迟 P99','vision_p99_ms','ms'),('画面年龄 P99','age_p99_ms','ms'),('跳过的视觉周期','missed','次'),('视觉联锁等待','hold_s','s'),('物理预测平均耗时','plan_mean_ms','ms'),('物理预测 P99','plan_p99_ms','ms'),('预测候选总数','candidates','条'),('排除的候选','rejected','条'),('画面更新间隔 P99','render_p99_ms','ms'),('后台 Qwen 平均首 token','ttft_ms','ms'),('后台 Qwen 平均总耗时','qwen_ms','ms'),('CPU 占用','cpu_cores','核'),('整机 GPU 利用率','gpu_pct','%'),('整机共享内存','ram_mb','MB'),('EMC 利用率','emc_pct','%'),('上下层最大水平偏移','max_xy_mm','mm'),('手指接触上层','upper_contact_ticks','步'),('瓶身抬升','bottle_raised_mm','mm'),('双手最大倾角','peak_tilt_deg','°'),('碰撞步数','collision_ticks','步'),('已收纳','stowed','件')]
class Trend(QWidget):
 def __init__(self):
  super().__init__();self.setFixedHeight(160);self.series=[]
 def read(self,d,pair):
  self.series=[]
  for m in pair:
   try:
    with (d/(m+'_events.csv')).open() as f:
     self.series.append([(float(r['plan_ms']),float(r['end_ms'])-float(r['plan_ms'])) for r in csv.DictReader(f) if r['lane']=='V'])
   except (OSError,ValueError,KeyError):self.series.append([])
  self.update()
 def paintEvent(self,event):
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
  p.fillRect(self.rect(),QColor('#f5f8fd'))
  w=self.width()-85;h=self.height()-53
  t=max([x for line in self.series for x,y in line]+[1]);v=50*math.ceil(max([y for line in self.series for x,y in line]+[50])/50)
  for val in [0,33,v]:
   yy=26+h-int(h*val/v)
   p.setPen(QColor('#516486'));p.drawText(5,yy+4,str(val))
   p.setPen(QPen(QColor('#bbcded'),1,Qt.DashLine));p.drawLine(49,yy,49+w,yy)
  p.setPen(QColor('#516486'));p.drawText(49,17,'视觉延迟  /  ms');p.drawText(w+13,h+46,f'{t/1000:.1f} s')
  for i,line in enumerate(self.series):
   p.setPen(QPen(QColor(['#d47822','#2855de'][i]),1.5))
   p.drawText(w-191+126*i,17,['A','B'][i])
   prev=None
   for x,y in line:
    pt=(49+round(w*x/t),26+h-round(h*y/v))
    if prev:p.drawLine(*prev,*pt)
    prev=pt
  p.end()
class Reports(QDialog):
 def __init__(self,parent):
  super().__init__(parent);self.setAttribute(Qt.WA_DeleteOnClose)
  self.setWindowTitle('EdgeHarness · A/B 实验记录');self.resize(800,765)
  self.setStyleSheet('QDialog{background:#fff} QComboBox{padding:7px;background:#f4f7fd;border:1px solid #d6dfea;border-radius:6px} QHeaderView::section{background:#eaf0fa;border:0;padding:6px} QTableWidget{border:none;alternate-background-color:#f5f8fd}')
  l=QVBoxLayout(self);l.setContentsMargins(21,18,21,18);l.setSpacing(10)
  self.options=QComboBox();l.addWidget(self.options);self.trend=Trend();l.addWidget(self.trend)
  self.table=t=QTableWidget(0,4);t.setHorizontalHeaderLabels(['指标','A  直接推理','B  Harness','B 相对 A'])
  t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);t.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeToContents)
  t.verticalHeader().hide();t.setShowGrid(False);t.setAlternatingRowColors(True);t.setEditTriggers(QAbstractItemView.NoEditTriggers);l.addWidget(t)
  self.note=QLabel();self.note.setWordWrap(True);l.addWidget(self.note)
  self.data=[]
  for f in sorted(Path('runs').glob('*/summary.json'),reverse=True):
   try:
    rows=json.loads(f.read_text())
    by={r['mode']:r for r in rows}
    base='b' if 'b' in by else 'r'
    if base not in by:continue
    for alt in ('r','m','h','c','g'):
     if alt not in by or alt==base:continue
     x=by[base];label=('指令 · ' if x.get('custom') else '')+NAMES[x['scenario']]
     order='A → B' if rows.index(x)<rows.index(by[alt]) else 'B → A'
     self.data.append((f.parent,[x,by[alt]]))
     self.options.addItem(f"{f.parent.name[:15]}  ·  {label}  ·  {LABELS[base]} / {LABELS[alt]}  ·  {order}")
   except (ValueError,KeyError,OSError,TypeError):continue
  if self.data:self.options.currentIndexChanged.connect(self.pick);self.pick(0)
  else:self.note.setText('还没有完整记录。关闭本窗口，在当前场景点击「预设 A/B」。')
 def pick(self,i):
  folder,(a,b)=self.data[i];self.trend.read(folder,[a['mode'],b['mode']])
  self.table.setHorizontalHeaderLabels(['指标','A  '+LABELS[a['mode']],'B  '+LABELS[b['mode']],'B 相对 A'])
  rows=[['任务结果',*['通过' if x['success'] else '失败' for x in [a,b]],'—']]
  for label,key,unit in FIELDS:
   x,y=a.get(key),b.get(key)
   if x==y==None:continue
   rows.append([label+'  /  '+unit,*[str(z) if z is not None else '—' for z in [x,y]],f'{(y/x-1)*100:+.1f}%' if x and y!=None else '—'])
  self.table.setRowCount(len(rows))
  for r,row in enumerate(rows):
   self.table.setRowHeight(r,27)
   for c,val in enumerate(row):
    cell=QTableWidgetItem(val);cell.setTextAlignment(Qt.AlignCenter if c else Qt.AlignVCenter|Qt.AlignLeft)
    if c in [1,2]:cell.setForeground(QColor('#af5812' if c==1 else '#234ec4'))
    self.table.setItem(r,c,cell)
  errors='  '.join(str(x.get('error','')) for x in (a,b)).strip()
  self.note.setText((errors or '视觉延迟从计划发起到结果返回。33 ms 为视觉周期，CPU 统计界面与推理进程。')+'\n'+str(folder.resolve()))
