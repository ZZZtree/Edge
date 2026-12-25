from loop import *
from scene import *
import psutil,csv,os,hashlib,subprocess,random
out=Path(sys.argv[1]);out.mkdir(exist_ok=False)
base=Path(__file__).parent
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def command(c):
 try:return subprocess.check_output(c,shell=True,stderr=subprocess.DEVNULL,text=True).strip()
 except:return None
manifest=dict(seed=list(range(142,156)),mode=2,model=Path('runs/loop41-base/model.sha').read_text().strip(),backend='Managed local libeh41',mujoco=mj.__version__,clock='monotonic_ns',power=command('nvpmodel -q'),cpu=command('cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor'),hash={f.name:digest(f) for f in base.iterdir() if f.suffix in ['.py','.cpp','.hpp','.so']},warmup='cold direct then warm direct and scheduler',trial='move.py ABCD 12 warm pairs + 10 change pairs + 4 no-change pairs',policy='greedy grammar 120 max; fixed prefill mode 2 adaptive; no vision')
(out/'manifest.json').write_text(json.dumps(manifest,indent=1))
stream=(out/'events.jsonl').open('w');trials=(out/'trials.jsonl').open('w')
done=th.Event();proc=psutil.Process()
def monitor():
 gpu=Path('/sys/devices/platform/bus@0/17000000.gpu/load')
 with (out/'resources.csv').open('w') as f:
  w=csv.writer(f);w.writerow('ts_ns cpu_cores rss_mib available_mib buffer_mib gpu_pct emc_pct emc_mhz power_w temp_c'.split())
  proc.cpu_percent()
  while not done.wait(.2):
   w.writerow([ns(),proc.cpu_percent()/100,proc.memory_info().rss/2**20,psutil.virtual_memory().available/2**20,None,int(gpu.read_text())/10 if gpu.exists() else None,None,None,None,None])
thread=th.Thread(target=monitor);thread.start()
def flush(tag,events,**result):
 for e in sorted(events,key=lambda e:e['ts_ns']):print(json.dumps(dict(run_id=tag,**e),ensure_ascii=False),file=stream)
 stream.flush();print(json.dumps(dict(run_id=tag,**result)),file=trials,flush=True)
 print(tag,{k:v for k,v in result.items() if not isinstance(v,list)},flush=True)
def req(s,goal,frame,t,priority=0,state=('belt',),skill='belt-v1'):
 return Request(s.task,s.rev,s.epoch,frame,t,t+4_000_000_000,goal,'carry',state,priority=priority,skill=skill)
def check():
 ev=[];s=Scheduler(x,ev);s.change('new','test')
 for ix,name in enumerate(['cold']+list('ABBA'*6)):
  h=req(s,goal,0,ns(),1);t=ns()
  if name=='B':
   z=s.submit(h);assert z.done.wait(10);value=z.result
  else:
   z=Handle(h,100+ix);z.flag=C.c_void_p(x.lib.create41());value=x.run(z);x.lib.destroy41(z.flag)
   s.log(z,'direct',t,elapsed=(ns()-t)/1e6,blocks=list(z.trace[8:8+z.trace[4]]),saved=z.trace[5])
  assert value=='二号包裹→收纳槽',value
  flush(name+str(z.id),ev,ms=(ns()-t)/1e6,output=value);ev.clear()
 h=s.submit(req(s,goal,0,ns()));time.sleep(.06)
 assert s.submit(req(s,goal,1,ns())).status=='rejected'
 q=s.submit(req(s,goal,0,ns(),1));assert s.cancel(q)=='removed';assert not s.release(q)
 s.change('pause');s.change('resume');s.change('replace');assert h.done.wait(5)
 assert not s.commit(h,('belt',),'二号包裹→收纳槽')
 h=s.submit(req(s,goal,0,ns(),1));assert h.done.wait(6)
 assert h.status=='ready' and not s.commit(h,('moved',),h.result) and not s.commit(h,('belt',),h.result,'failed')
 s.change('reset');assert not s.commit(h,('belt',),h.result)
 from dataclasses import replace
 assert s.submit(replace(req(s,goal,1,ns()),deadline_ns=ns()-1)).status=='rejected'
 h=s.submit(req(s,goal,0,ns()));time.sleep(.52);s.change('reset');s.close()
 assert h.done.is_set() and h.status!='committed'
 flush('faults',ev,ok=True)
def physical(mode,seed,change):
 ev=[];s=Scheduler(x,ev,abort=mode in ('D','N'));s.change('new',str(seed))
 predict=mode in ('D','C');tag=f'{mode}-{seed}-{change}'
 d=mj.MjData(m);d.ctrl[:]=d.qpos[-6:]=fingers(.24,0,.13,.05)
 def step():
  d.qvel[0]=speed;mj.mj_step(m,d)
 for _ in range(50):step()
 lags=[];ticks=[];steps=[];cur=None;old=None
 t=ns();rev=0
 def tick():
  due=t+len(lags)*10_000_000
  wait=(due-ns())/1e9
  if wait>0:time.sleep(wait)
  st=ns()
  for _ in range(5):step()
  fin=ns();lags.append((fin-due)/1e6);ticks.append(fin);steps.append((fin-st)/1e6)
 if predict:cur=s.submit(req(s,goal if not change else random.Random(seed+100).choice(['把一号包裹放进收纳槽','把三号包裹放进收纳槽']),0,t))
 x0=float(d.qpos[-6]);xs=[]
 for i in range(50):
  u=(i+1)/50
  d.ctrl[:]=fingers(.24*(1-u*u*(3-2*u)),0,.13,.05)
  tick()
  xs.append(float(d.qpos[-6]))
  if change and i+1==change:
   rev=ns();s.change('replace')
   if cur:old=cur
   if predict:cur=s.submit(req(s,goal,i+1,rev,1))
   ev.append(dict(ts_ns=rev,event='replace',revision=s.rev,scene_epoch=s.epoch,task_id=s.task))
 gate=t+500_000_000
 ev.append(dict(ts_ns=ns(),event='return_end',left_x=xs[-1],start_x=x0,task_id=s.task,revision=s.rev,scene_epoch=s.epoch))
 assert x0-xs[-1]>.22 and abs(xs[-1]+.05)<.01
 while ns()<gate:time.sleep(max(0,(gate-ns())/1e9))
 if not cur:cur=s.submit(req(s,goal,50,gate,1))
 while not cur.done.is_set() or ns()<gate:tick()
 ready=ns()
 y=d.qpos[9];state=('belt',) if abs(y-speed*(d.time-.1))<.015 and abs(d.qpos[10]-.02)<.006 and d.ctrl[3]-d.ctrl[0]>.08 else ('invalid',)
 ok=s.commit(cur,state,'二号包裹→收纳槽')
 peak=hold=0
 if ok:
  for seconds,target in [(.3,fingers(0,y+speed*.3,.021,.05)),(.14,fingers(0,y+speed*.44,.021,.024)),(.35,fingers(0,y+.01,.14,.024)),(.7,fingers(.3,0,.14,.024)),(.35,fingers(.3,0,.03,.024)),(.12,fingers(.3,0,.03,.05)),(.5,fingers(.3,0,.14,.05))]:
   start=d.ctrl.copy();n=round(seconds*100)
   for i in range(n):
    u=(i+1)/n;d.ctrl[:]=start+(target-start)*(u*u*(3-2*u));tick()
    a,b,z=d.qpos[8:11];peak=max(peak,z)
    hold=hold+.01 if abs(a-.3)<.078 and abs(b)<.078 and abs(z-.02)<.002 and d.ctrl[3]-d.ctrl[0]>.08 else 0
  s.log(cur,'action_done',hold=hold,peak=peak)
 finish=ns();s.close()
 ok=bool(ok and peak>.1 and hold>=cfg['required_dwell_s'])
 s.log(cur,'physical_check',ok=ok)
 flush(tag,ev,xs=xs,actual_change_ms=(rev-t)/1e6 if rev else None,ok=ok,mode=mode,change=change,wall=(finish-t)/1e6,wait=(ready-gate)/1e6,replan=(cur.end-rev)/1e6 if rev else None,ack=(old.trace[0]-rev)/1e6 if old and old.trace[0] else None,remaining=(old.end-rev)/1e6 if old else None,lag=lags,steady=lags[100:],step=steps,late=sum(v>10 for v in lags),n=len(lags),p99=float(np.percentile(lags,99)),result=cur.result,peak=float(peak),hold=hold)
x=None
try:
 x=Backend()
 check()
 for seed in range(142,152):
  rng=random.Random(seed)
  change=rng.choice([20,30,40])
  for mode in ('CD' if seed%2==0 else 'DC'):physical(mode,seed,change)
 for i,mode in enumerate('DBBDDBBD'):physical(mode,152+i//2,0)
 print('FINAL',x.stats(),x.details())
finally:
 if x:x.close()
 done.set();thread.join();stream.close();trials.close()
