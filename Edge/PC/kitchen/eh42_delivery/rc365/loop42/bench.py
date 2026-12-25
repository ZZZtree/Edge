from adapter import *
from scene import m,speed,fingers
import psutil,csv,subprocess,statistics as st
from concurrent.futures import ThreadPoolExecutor
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):
 try:return int(Path(path).read_text())
 except OSError:return 0
class Record:
 def __init__(self,d):
  self.d=d;d.mkdir(exist_ok=False)
  self.f=(d/'trials.jsonl').open('w');self.e=(d/'events.jsonl').open('w')
  self.stop=th.Event();self.gpu=deque(maxlen=4);self.tag='init'
  self.mon=th.Thread(target=self.monitor);self.mon.start()
 def manifest(self,r,**args):
  b=Path(__file__).parent
  self.data=dict(power=subprocess.getoutput('nvpmodel -q'),governor=subprocess.getoutput('cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor'),model=Path('runs/loop41-base/model.sha').read_text(),vision=digest('vision.plan'),voice=digest('command.pcm'),mujoco=mj.__version__,images=[hashlib.sha256(v.tobytes()).hexdigest() for v in r.frames],labels=r.labels,voice_text=r.text,code={p.name:digest(p) for p in b.iterdir() if p.suffix in ['.py','.cpp','.hpp','.so'] and p.name!='libeh41.so'},clock='monotonic_ns',capabilities=[a.capabilities() for a in [r.s,r.v,r.a]],**args)
  (self.d/'manifest.json').write_text(json.dumps(self.data,indent=2,ensure_ascii=False))
 def monitor(self):
  p=psutil.Process();p.cpu_percent()
  with (self.d/'resources.csv').open('w',newline='') as f:
   w=csv.writer(f);w.writerow('ts_ns run_id cpu_cores rss_mib available_mib gpu_pct gpu_mhz emc_pct emc_mhz rails_w cpu_c threads'.split())
   while not self.stop.wait(.1):
    g=read('/sys/devices/platform/bus@0/17000000.gpu/load')/10;self.gpu.append(g)
    root='/sys/class/hwmon/hwmon1/'
    power=sum(read(root+'in%d_input'%i)*read(root+'curr%d_input'%i) for i in (1,2,3))/1e6
    w.writerow([ns(),self.tag,p.cpu_percent()/100,p.memory_info().rss/1048576,psutil.virtual_memory().available/1048576,g,read('/sys/class/devfreq/17000000.gpu/cur_freq')/1e6,None,None,power or None,read('/sys/class/thermal/thermal_zone0/temp')/1000,p.num_threads()])
 def flush(self,r,**row):
  for e in sorted(r.events,key=lambda e:e['ts_ns']):print(json.dumps(dict(run_id=self.tag,**e),ensure_ascii=False),file=self.e)
  self.e.flush();r.events.clear()
  print(json.dumps(dict(run_id=self.tag,**row),ensure_ascii=False),file=self.f,flush=True)
 def close(self):
  self.stop.set();self.mon.join();self.f.close();self.e.close()
def control(t,n):
 d=mj.MjData(m);d.ctrl[:]=d.qpos[-6:]=fingers(.24,0,.13,.05)
 lag=[]
 for i in range(n):
  due=t+i*10_000_000;wait(due)
  u=min(1.,(i+1)/50);d.ctrl[:]=fingers(.24*(1-u*u*(3-2*u)),0,.13,.05)
  for _ in range(5):d.qvel[0]=speed;mj.mj_step(m,d)
  lag.append((ns()-due)/1e6)
 return lag
def vision(r,log,t,n,mode,cams,count):
 frames=[];r.v.x.records.clear();l=r.x.lib;skipped=0
 for i in range(n):
  due=t+i*1_000_000_000//30;wait(due)
  if ns()-due>=33_333_333:
   skipped+=cams;continue
  for cam in range(cams):
   delay=0;phase=l.phase_eh()
   if mode=='F' and phase and log.gpu and sum(log.gpu)/len(log.gpu)>65 and ns()-due<10_000_000:
    begin=ns();until=begin+1_500_000
    while l.phase_eh()==phase and ns()<until:time.sleep(.00015)
    delay=(ns()-begin)/1e6
   h=r.v.issue(i,due,(cam,mode,count));values=r.v.result(h)
   done=ns()
   assert len(values)==count and all(value==r.labels[cam] for value in values)
   frames.append([i,cam,(done-due)/1e6,delay,phase])
 records=list(r.v.x.records);calls=sum(not rec[-1] for _,_,rows in records for rec in rows)
 copies=sum(len(set(v[1] for v in rows)) for _,_,rows in records)
 assert calls==len(frames)*(1 if mode in ('M','F') else count)
 assert copies==len(frames)*(count if mode=='I' else 1)
 assert len(frames)+skipped==n*cams
 return dict(frames=frames,skipped=skipped,calls=calls,records=records,logical_copies=copies*1296000,download=calls*8,format_bytes=calls*3*640*640*4)
def voice(r,t):
 side=r.a.x;side.reset_voice();data=[];lags=[]
 for i in range(len(side.packets)):
  due=t+min(i+1,len(side.packets)-1)*40_000_000;wait(due)
  data.append(r.a.result(r.a.issue(i,due,())))
  lags.append((ns()-due)/1e6)
 return dict(audio=data,audio_ms=lags,match=[v for v in data if v]==[v for v in r.text if v])
def release(r,log):
 print('STATS',r.x.stats(),r.x.details(),flush=True)
 r.x.unload(1);r.x.unload(0)
 d=r.x.details();s=r.x.stats()
 (log.d/'final.json').write_text(json.dumps(dict(details=d,stats=s)))
 assert d['used']==d['device']==s['live']==0 and d['alloc']==d['release'] and s['granted']==s['returned'] and not any(r.x.refs)
def test(r,log,p,kind,mode,ix,n=36):
 log.tag=f'{kind}-{ix}-{mode}';cams=2 if kind=='dual' else 1;count=1 if kind=='single' else 3
 r.s.change('new');r.v.change('new')
 l=r.x.lib;steps=l.steps_eh();total=l.duration_eh()
 t=ns()+50_000_000
 c=p.submit(control,t,round(n*100/30));v=p.submit(vision,r,log,t,n,mode,cams,count)
 wait(t)
 h=ask(r.s,1,'把二号包裹放进收纳槽') if kind=='dual' else None
 data=v.result();lag=c.result()
 if h:
  assert h.done.wait(8) and h.result=='二号包裹→收纳槽'
 wait(t+n*1_000_000_000//30)
 elapsed=(ns()-t)/1e6
 log.flush(r,mode=mode,kind=kind,lag=lag,n=n,cams=cams,count=count,wall=elapsed,plan=(h.end-h.submitted)/1e6 if h else None,steps=l.steps_eh()-steps,decode_ms=(l.duration_eh()-total)/1e6,**data)
 print(log.tag,len(data['frames']),data['skipped'],round(max(a[2] for a in data['frames']),2),sum(v>10 for v in lag),round(elapsed),flush=True)
def main():
 log=Record(Path(sys.argv[1]));r=None
 try:
  r=Rig();r.warm();log.manifest(r,scenario='vision',repeat=2,order='ISMF/FMSI',frames=36)
  with ThreadPoolExecutor(2) as p:
   for kind in ('single','triple','dual'):
    for i,order in enumerate(['ISMF','FMSI']):
     for mode in order:test(r,log,p,kind,mode,i)
  release(r,log)
 finally:
  if r:r.close()
  log.close()
if __name__=='__main__':main()

