"""Synthetic trajectory producer, real 100 Hz playback clock. No hardware."""
from pathlib import Path
import time,math,json,sys,random,threading,statistics as st,hashlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
ns=time.monotonic_ns
tick=10_000_000
@dataclass(frozen=True)
class Segment:
 epoch:int
 index:int
 first:int
 last:int
 dt:int
 start:float
 points:tuple
 submitted:int
 ready:int
 expiry:int
def target(i):return .12*math.sin(i*1.2)
def policy(epoch,i,delay,stamp,stop):
 if stop.wait(delay/1000):return None
 a,b=target(i),target(i+1)
 points=tuple(a+(b-a)*u**3*(10+u*(-15+6*u)) for u in (j/50 for j in range(1,51)))
 return Segment(epoch,i,i*50,i*50+49,tick,a,points,stamp,ns(),stamp+850_000_000)
def usable(c,epoch,index,pos,t):
 return c is not None and c.epoch==epoch and c.first==50*index and c.last==50*index+49 and c.dt==tick and abs(c.start-pos)<1e-8 and c.ready<=t<c.expiry
def consume(ex,delays,pipeline,interrupt=False):
 stop=threading.Event();epoch=1
 def submit(i):return ex.submit(policy,epoch,i,delays[i],ns(),stop)
 times=[];ctrl=[];gaps=[];events=[];lead=[];seams=[];vseams=[];trace=[];pos=0;velocity=0;idle=0;seg=None;pending=None;idx=0;j=0;steps=0
 t0=ns();pending=submit(0);due=t0;stop_at=t0+810_000_000
 try:
  while idx<len(delays):
   dt=due-ns()
   if dt>0:time.sleep(dt/1e9)
   t=ns()
   if interrupt and t>=stop_at:
    epoch+=1;stop.set()
    if pending:pending.cancel()
    seg=None
    return dict(stop_ms=(ns()-stop_at)/1e6,steps=steps,held=pos,rev=epoch)
   if seg is None and pending is None:pending=submit(idx)
   if seg is None and pending.done():
    seg=pending.result();pending=None
    assert usable(seg,epoch,idx,pos,t)
    times.append((seg.ready-seg.submitted)/1e6)
    gaps.append(idle*10);idle=0
    events.append(dict(index=idx,requested=seg.submitted,ready=seg.ready,activate=t,epoch=epoch))
    lead.append(min(50,math.ceil((max(times[-8:])+35)/10)))
    seams.append(abs(pos-seg.start));vseams.append(abs((seg.points[0]-pos)*100-velocity))
   if seg is None:
    idle+=1;velocity=0.
   else:
    if pipeline and idx+1<len(delays) and pending is None and j>=50-lead[-1]:pending=submit(idx+1)
    assert seg.epoch==epoch and seg.first+j==steps and seg.first+j<=seg.last
    if t-due>=tick:raise RuntimeError('late point, hold instead of replay')
    val=seg.points[j];velocity=(val-pos)*100;pos=val
    assert abs(pos)<=.121 and abs(velocity)<1
    trace.append(pos);steps+=1;j+=1
    if j==50:seg=None;idx+=1;j=0
   ctrl.append((ns()-due)/1e6);due+=tick
  time.sleep(max(0,(due-ns())/1e9))
  return dict(elapsed_ms=(ns()-t0)/1e6,compute=times,lead_ticks=lead,holds=gaps,initial=gaps[0],idle=sum(gaps),starved=sum(v>0 for v in gaps[1:]),longest=max(gaps[1:]),max_dx=max(seams),max_dv=max(vseams),ctrl=ctrl,events=events,steps=steps,trace=trace)
 finally:
  stop.set()
  if pending and not pending.cancel():pending.result()
def main(out):
 out.mkdir(exist_ok=False)
 rng=random.Random(142)
 profiles={str(k):[k]*20 for k in (150,50,350,600)}
 profiles['jitter']=[rng.randint(50,420) for _ in range(20)]
 (out/'manifest.json').write_text(json.dumps(dict(profiles=profiles,seed=142,source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),clock='monotonic_ns',synthetic=True,steps=50,hz=100)))
 with ThreadPoolExecutor(1) as ex,(out/'trials.jsonl').open('w') as f:
  probe=policy(1,0,0,ns(),threading.Event())
  assert not usable(probe,2,0,0,ns()) and not usable(probe,1,0,0,probe.expiry) and not usable(probe,1,0,.11,ns())
  for mode in [False,True]:
   for when in [150,600]:
    a=consume(ex,[when]*3,mode,True)
    print(json.dumps(dict(stop=True,async_mode=mode,delay=when,**a)),file=f,flush=True)
  for i,(name,delays) in enumerate(profiles.items()):
   ref=None
   for mode in ([False,True] if i%2==0 else [True,False]):
    a=consume(ex,delays,mode)
    assert a['steps']==1000 and (ref is None or a['trace']==ref)
    ref=a['trace']
    print(json.dumps(dict(profile=name,async_mode=mode,**a)),file=f,flush=True)
    print(name,mode,a['elapsed_ms'],a['idle'],a['starved'],max(a['ctrl']),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]))

