"""Recorded, repeatable background model load on the rendered MuJoCo camera."""
import os,tempfile,math,time,struct,json,fcntl,csv,re
from pathlib import Path
from PyQt5.QtCore import QProcess,QTimer,Qt
from PyQt5.QtGui import QImage
from tasks import full
import control
from spatial import free,touches
from lid import Lid
def p99(a):return round(sorted(a)[math.ceil(len(a)*.99)-1],2) if a else None
class Load:
 def __init__(self,w):
  self.w=w;self.proc=None;self.running=False;self.trials=[];self.index=0;self.active=False
  self.tmp=None;self.file=None;self.sys=None
 def start(self,custom=None,prompt=''):
  if self.running:return
  self.custom=prompt;self.w.reset();self.running=True;self.w.busy=True;self.w.updateButtons()
  self.w.plan.setPlainText('正在预热 YOLOX-S、Vosk 和并发 Qwen 3.5 9B 实例…')
  self.w.notice.setText('对照模式使用固定任务。重置场景可中止。')
  self.w.ms.clear();self.w.act='预热中';self.w.updateStats()
  self.w.timing.setText('等待两轮结果…')
  self.tmp=tempfile.TemporaryDirectory(dir='/dev/shm');self.root=Path(self.tmp.name)
  self.results=Path('runs')/(time.strftime('%Y%m%d-%H%M%S')+'-'+self.root.name)
  self.results.mkdir(parents=True)
  self.file=open(self.root/'pixels','w+b',buffering=0)
  self.proc=p=QProcess(self.w)
  p.setStandardErrorFile(str(self.results/'runtime.log'))
  p.readyReadStandardOutput.connect(self.read)
  p.finished.connect(lambda *args:self.failed(p))
  p.errorOccurred.connect(lambda *args:self.failed(p) if p.state()==QProcess.NotRunning else None)
  self.trials=[];self.index=0
  self.scenario='stack' if free(self.w.sim) else 'bottle' if isinstance(self.w.sim,Lid) else 'dual' if self.w.sim.dual else 'full' if self.w.longMode.isChecked() else 'drawer'
  self.gate=self.w.guard.isChecked()
  self.plan=['out','back'] if self.w.sim.dual else full if self.scenario=='full' else ['open','red','shut','home']
  if self.scenario=='stack':self.plan=[('pick','red'),('on','green'),('side_pick','green'),('place','left')]
  if self.scenario=='bottle':self.plan=control.expand(self.w.sim,[('under','bottle')])
  if custom is not None:
   self.plan=custom
   self.w.fill(prompt)
   self.w.notice.setText('两轮从相同初始布局运行同一份模型计划')
  (self.results/'task.json').write_text(json.dumps(dict(custom=bool(prompt),plan=self.plan,scenario=self.scenario),ensure_ascii=False,indent=2))
  option=self.w.strategy.currentData()
  self.sequence=[option,'b'] if self.w.reverse.isChecked() else ['b',option]
  self.w.view.reset();self.stamps={};self.seq=0;self.publish()
  p.start(str(Path('load/worker').resolve()),[str(Path.home()/'models/qwen3.5-9b-q4_k_m.gguf'),str(self.root)])
 def failed(self,p):
  if self.proc is p and self.running:
   self.cancel();self.w.error('并发后端未能运行。请检查 runs 下的 runtime.log')
 def cancel(self):
  self.running=False;self.active=False
  if hasattr(self.w.sim,'rollout_workers'):self.w.sim.rollout_workers=4
  for k in ('proc','sys'):
   p=getattr(self,k);setattr(self,k,None)
   if p:
    if p.state()!=QProcess.NotRunning:
     p.terminate()
     if not p.waitForFinished(450):p.kill();p.waitForFinished(300)
    p.deleteLater()
  if self.file:self.file.close();self.file=None
  if self.tmp:self.tmp.cleanup();self.tmp=None
 def publish(self):
  self.seq+=1
  self.stamps[self.seq]=time.monotonic()
  img=self.w.view.image.scaled(640,640,Qt.IgnoreAspectRatio,Qt.FastTransformation).rgbSwapped().convertToFormat(QImage.Format_RGB888)
  data=img.constBits().asstring(img.byteCount())
  fd=self.file.fileno()
  fcntl.flock(fd,fcntl.LOCK_EX)
  try:
   os.pwrite(fd,data,0);os.pwrite(fd,struct.pack('i',self.seq),len(data))
  finally:fcntl.flock(fd,fcntl.LOCK_UN)
  if self.seq%6==1:
   sim=self.w.sim
   if free(sim):s=f"stacking, red height {sim.xyz('red')[2]:.3f} green height {sim.xyz('green')[2]:.3f} m"
   elif isinstance(sim,Lid):s=f"lid release {sim.released}, lift {sim.pos()[2]:.3f} m"
   else:s=('cooperative heavy beam, height %.3f m, tilt %.3f deg'%(sim.xyz('beam')[2],sim.tilt) if sim.dual else 'desk cleanup, stowed %d of 11, drawer travel %.3f m'%(len(sim.done),sim.rail()))
   (self.root/'next').write_text(s+' '+sim.phase)
   (self.root/'next').replace(self.root/'state')
 def prepare(self):
  self.w.sim.reset();self.w.view.renderFrame();self.stamps={};self.seq=0;self.publish()
  self.mode=self.sequence[self.index]
  self.failure='';self.events=[];self.profile=[];self.control=[];self.steps=[];self.hw=[];self.cpu0=self.ticks()
  self.w.busy=True;self.w.task=None;self.w.plan.setPlainText('等待负载同步…')
  (self.root/'stop').unlink(missing_ok=True)
  # m reuses the exact r GPU backend and changes only CPU rollout parallelism.
  self.w.sim.rollout_workers=min(self.w.sim.budget,os.cpu_count() or 4) if self.mode=='m' and self.scenario in ('stack','bottle') else 4
  backend='r' if self.mode=='m' else self.mode
  self.proc.write((backend+'\n').encode())
 def begin(self):
  w=self.w;self.active=True
  self.lastStamp=self.stamps[1];self.holdTicks=0;self.driveAge=[];self.blocked=False
  self.startTime=time.monotonic();self.t0=w.sim.d.time
  w.task=w.program();w.commands=self.plan;w.prompt=self.title()+'　·　'+(self.custom or '固定动作对照')
  w.act='执行中';w.lastTick=self.startTime;w.clock.start();w.updateButtons()
  self.update()
 def ticks(self):
  vals=[]
  for pid in (os.getpid(),self.proc.processId()):
   fields=Path('/proc/%d/stat'%pid).read_text().rsplit(')',1)[1].split()
   vals.append(int(fields[11])+int(fields[12]))
  return sum(vals)
 def titleFor(self,r):return 'A' if r['mode']=='b' else 'B'
 def title(self):return 'A  直接推理' if self.mode=='b' else 'B  Harness'
 def read(self):
  while self.proc and self.proc.canReadLine():
   line=bytes(self.proc.readLine()).decode('utf8','ignore').strip().split()
   if not line:continue
   if line[0]=='READY':
    self.sys=QProcess(self.w);self.sys.readyReadStandardOutput.connect(self.telemetry)
    self.sys.start('/usr/bin/tegrastats',['--interval','200'])
    self.prepare()
   elif line[0]=='START':self.begin()
   elif line[0]=='DONE':self.complete()
   elif line[0]=='K' and len(line)==6:self.profile.append(list(map(float,line[1:])))
   elif line[0] in ('V','S','Q') and len(line)==6:
    row=[line[0]]+list(map(float,line[1:]))
    if row[0]=='V':
     self.lastStamp=self.stamps.get(int(row[-1]),self.lastStamp)
    self.events.append(row)
 def telemetry(self):
  while self.sys and self.sys.canReadLine():
   s=bytes(self.sys.readLine()).decode(errors='ignore')
   if self.active:
    def val(expr):
     v=re.search(expr,s);return int(v[1]) if v else None
    self.hw.append([round(time.monotonic()-self.startTime,3),val(r'GR3D_FREQ\s+(\d+)%'),val(r'EMC_FREQ\s+(\d+)%'),val(r'RAM (\d+)/')])
 def update(self):
  if not self.active:return
  self.w.ms.setText(self.title()+f'  {time.monotonic()-self.startTime:.1f} s')
  v=[e[2]-e[1] for e in self.events if e[0]=='V']
  label='　'.join(f"{r['mode']}  {r['vision_p99_ms']} ms / {r['missed']} 帧" for r in self.trials)
  self.w.timing.setText((label or '视觉 P99 / 跳帧　·　按 33 ms 周期采样')+'\n'+self.title()+f"   {p99(v) or 0} ms / {int(sum(e[3] for e in self.events if e[0]=='V'))} 帧")
 def stale(self):
  now=time.monotonic()
  self.control.append((now-self.startTime)*1000)
  age=(now-self.lastStamp)*1000
  self.driveAge.append(round(age,2))
  self.blocked=self.gate and age>160
  return self.blocked
 def step(self):
  self.publish()
  s=self.w.sim
  mechanical=s.tilt if s.dual else s.pos()[2]*1000 if isinstance(s,Lid) else s.xyz('green')[2]*1000 if free(s) else s.rail()*1000
  self.steps.append([round((time.monotonic()-self.startTime)*1000,3),round(s.d.time-self.t0,4),s.phase,round(mechanical,4),len(s.done),self.driveAge[-1] if self.driveAge else 0,int(self.blocked)])
  if self.seq%6==0:self.update()
 def stop(self):
  self.active=False;self.wall=time.monotonic()-self.startTime;self.cpu=(self.ticks()-self.cpu0)/os.sysconf('SC_CLK_TCK')/self.wall
  (self.root/'stop').touch();self.w.clock.stop();self.w.task=None
  self.w.act='结算中';self.w.ms.setText('等待在途推理…')
 def complete(self):
  w=self.w;s=w.sim
  v=[e for e in self.events if e[0]=='V' and e[1]<self.wall*1000]
  q=[e for e in self.events if e[0]=='Q' and e[1]<self.wall*1000]
  if not v or not self.steps:
   self.cancel();w.error('计时数据不足');return
  lat=[e[2]-e[1] for e in v]
  def mean(xs):return round(sum(xs)/len(xs),2) if xs else None
  pred=getattr(s,'pred',[])
  if self.custom:goal=not s.failed
  elif free(s):goal=s.lifted and s.held is None and touches(s,'red','green') and s.xyz('green')[0]<-.30 and s.drift<.012
  elif isinstance(s,Lid):goal=s.checked
  else:goal=not s.failed
  gaps=[b[0]-a[0] for a,b in zip(self.steps,self.steps[1:])]
  result=dict(mode=self.mode,scenario=self.scenario,age_limit_ms=160 if self.gate else None,hold_s=round(self.holdTicks*.002,3),age_p99_ms=p99(self.driveAge),wall_s=round(self.wall,3),physics_s=round(s.d.time-self.t0,3),vision_p99_ms=p99(lat),completed=len(lat),unique_frames=len(set(e[-1] for e in v)),missed=int(sum(e[3] for e in v)),late=sum(x>33 for x in lat),render_p99_ms=p99(gaps),qwen_count=len(q),ttft_ms=mean([e[4] for e in q]),qwen_ms=mean([e[2]-e[1] for e in q]),asr_count=sum(e[0]=='S' for e in self.events),cpu_cores=round(self.cpu,2),gpu_pct=mean([e[1] for e in self.hw if e[1]!=None]),emc_pct=mean([e[2] for e in self.hw if e[2]!=None]),success=bool(goal and not s.failed),stowed=len(s.done) if self.scenario in ('drawer','full') else None,drawer_mm=round(s.rail()*1000,2) if self.scenario in ('drawer','full') else None,peak_tilt_deg=round(s.tilt,3) if s.dual else None,collision_ticks=s.bumps if s.dual else None)
  result.update(custom=bool(self.custom),error=self.failure,ram_mb=mean([e[3] for e in self.hw if e[3]!=None]),frame_gaps_over_50ms=sum(g>50 for g in gaps),
    plan_count=len(pred),plan_p99_ms=p99([r['ms'] for r in pred]),plan_mean_ms=mean([r['ms'] for r in pred]),
    candidates=sum(r['batch'] for r in pred),rejected=sum(r['batch']-r['feasible'] for r in pred),
    seed=getattr(s,'layout',None),target_N=getattr(s,'setting',None),lift_mm=getattr(s,'lift_mm',None),
    max_xy_mm=round(s.drift*1000,3) if free(s) else None,upper_contact_ticks=s.upper_hits if free(s) else None,
    bottle_raised_mm=round(s.raised*1000,2) if isinstance(s,Lid) else None,independent_support=getattr(s,'checked',None))
  (self.results/(self.mode+'_predictions.json')).write_text(json.dumps(pred,indent=2,ensure_ascii=False))
  if self.scenario in ('bottle','stack'):
   result['candidate_budget']=s.budget
  ticks=[b-a for a,b in zip(self.control,self.control[1:])]
  result.update(control_gap_p99_ms=p99(ticks),control_gap_max_ms=round(max(ticks),2) if ticks else None,
    hits=sum(e[-1]==416 for e in q),reused_tokens=int(sum(max(0,e[-1]) for e in q)),
    cold_ms=mean([e[4] for e in q if e[-1]==0]),hot_ms=mean([e[4] for e in q if e[-1]>0]),
    q_skips=int(sum(e[3] for e in q)),camera_fps=round(len(set(e[-1] for e in v))/self.wall,3),
    ontime_pct=round(100*(len(lat)-result['late'])/(len(lat)+result['missed']),3),
    small_chunks=sum(int(e[0]) for e in self.profile),pf_yields=sum(int(e[2]) for e in self.profile),
    decode_yields=sum(int(e[4]) for e in self.profile),wait_ms=round(sum(e[1] for e in self.profile),3))
  if self.scenario=='full' and not self.custom:result['success'] = bool(result['success'] and len(s.done)==11 and s.rail()<.013)
  if self.scenario=='dual' and not self.custom:result['success'] &= {'out','back'}<=s.done
  result['workers']=s.rollout_workers if pred else None
  self.trials.append(result)
  for field,head,rows in [('control','wall_ms',[[x] for x in self.control]),('profile','n32 wait_ms prefill_yields cache_ms decode_yields',self.profile),('events','lane plan_ms end_ms skip label_or_ttft frame',self.events),('render','wall_ms physics_s phase deg_or_mm finished age_ms holding',self.steps),('sensors','time gpu emc ram',self.hw)]:
   with (self.results/(self.mode+'_'+field+'.csv')).open('w',newline='') as fp:
    writer=csv.writer(fp);writer.writerow(head.split());writer.writerows(rows)
  (self.results/'summary.json').write_text(json.dumps(self.trials,indent=2))
  print('TEST',json.dumps(result),flush=True)
  self.index+=1
  if self.index<len(self.sequence):self.prepare();return
  self.cancel()
  if hasattr(s,'rollout_workers'):s.rollout_workers=4
  w.busy=False;w.act='对照完成';w.ms.setText('两轮完成')
  w.plan.setHtml('<br>'.join('<b>'+('A 直接推理' if r['mode']=='b' else 'B Harness')+'</b>　'+('达标' if r['success'] else '失败')+f"""<br>视觉 P99 {r['vision_p99_ms']} ms　跳帧 {r['missed']}　超时 {r['late']}<br>视觉年龄 P99 {r['age_p99_ms']:.0f} ms　保持 {r['hold_s']:.2f} s<br>任务 {r['wall_s']:.2f} s　首 token {r['ttft_ms']:.0f} ms<br>CPU {r['cpu_cores']} 核　GPU {r['gpu_pct']}%<br>""" for r in sorted(self.trials,key=lambda r:r['mode'])))
  if self.scenario in ('stack','bottle'):
   w.timing.setText('\n'.join(f"{self.titleFor(r)}   预测均值 {r['plan_mean_ms']} ms  ·  {r['candidates']} 条候选" for r in sorted(self.trials,key=lambda r:r['mode'])))
  else:w.timing.setText('视觉结果超龄时保持关节目标，物理继续步进。' if self.gate else '未启用视觉超龄保持。')
  w.notice.setText('结果已保存，点击「实验记录」查看延迟曲线与资源对比。')
  w.updateStats();w.updateButtons()
