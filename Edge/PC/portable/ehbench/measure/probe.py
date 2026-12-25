"""Single executor. Producer timestamps come from the monotonic replay clock."""
from ctypes import CDLL,c_void_p,c_size_t
from collections import OrderedDict,deque
import time,os,sys,json,resource,math,multiprocessing as mp
now=time.monotonic
from monitor import *
from monitor import sample as collect
def tick(start,duration,core,q):
 if core is not None:os.sched_setaffinity(0,{core})
 base=stats();prev=None;migs=0;l=[]
 for n in range(duration*1000):
  t=start+n*.001
  if t>now():time.sleep(max(0,t-now()))
  l.append((now()-t)*1000)
  cpu=lib.sched_getcpu();migs+=prev!=None and cpu!=prev;prev=cpu
 q.put((l,migs,diff(base)))
def pct(xs,p=.95):
 return round(sorted(xs)[max(0,math.ceil(len(xs)*p)-1)],3) if xs else None
class Tier:
 def __init__(self,g,mode):
  self.g=g;self.mode=mode;self.hot=OrderedDict();self.cold={};self.hits=self.peak=self.evict=0
 def fetch(self,key,mb,budget):
  if not self.mode:return False
  hit=key in self.hot
  if hit:self.hits+=1;self.hot.move_to_end(key)
  while sum(v[0] for v in self.hot.values())+(0 if hit else mb)>budget:
   k,(size,p)=self.hot.popitem(last=False)
   self.g.release(p);self.evict+=1
  if not hit:
   self.hot[key]=(mb,self.g.reserve(mb));self.cold[key]=mb
  self.peak=max(self.peak,sum(v[0] for v in self.hot.values()))
  return hit
class Registry:
 def __init__(self):self.active='v1';self.prev=None;self.rollbacks=0
 def activate(self,k,valid):
  if valid:self.prev,self.active=self.active,k
 def monitor(self,correct):
  if not correct and self.prev:
   self.active,self.prev=self.prev,None;self.rollbacks+=1
def bench(mode,hz,duration):
 flags=set('share merge pool ahead cancel slice priority latest bg pin prefix budget'.split())
 if mode=='direct':flags.clear()
 elif mode=='lean':flags-=set('pin budget latest'.split())
 elif mode=='mini':flags-=set('pin budget latest prefix ahead'.split())
 elif mode!='full':
  for f in mode.split('+'):flags.remove(f)
 def on(x):return x in flags
 shared=on('share');merged=on('merge');pool=on('pool')
 cores=sorted(os.sched_getaffinity(0))
 q=mp.Queue();start=now()+.85
 stop=mp.Event();send=mp.Queue();monitor=mp.Process(target=collect,args=(start,stop,send,os.getpid()));monitor.start()
 proc=mp.Process(target=tick,args=(start,duration,cores[-1] if on('pin') else None,q));proc.start()
 if on('pin'):os.sched_setaffinity(0,cores[:-1])
 g=CDLL('./load.so');g.reserve.restype=c_void_p;g.release.argtypes=[c_void_p];g.freegpu.restype=c_size_t
 g.timing.restype=ctypes.c_float
 g.startgpu(1+8*(1 if shared else 3),pool);g.run(0,512,30,0)
 cache=Tier(g,mode!='direct');reg=Registry();sync=[];imu=deque(maxlen=256);sample=0
 assert now()<start
 time.sleep(max(0,start-now()))
 basecpu=stats();parts=[];vout=[];jobs=[];vis=deque();frames=drop=bg=alloc=cancel=stale=0
 ages=[];changes=[];events=[];actions=[];control=[];tot=duration*hz
 tbg=0;bgleft=0;group=0;cycles=duration;late=0
 def add(name,release,length,parents=()):
  jobs.append(dict(name=name,at=release,left=length,parents=parents,state='wait',init=False))
 # Each second has a superseded two-node chain and a three-command replacement.
 for n in range(cycles):
  t=n*1000
  add('old',t+10,180);add('dependent',t+10,65,(5*n,))
  add('new',t+53,90);add('independent',t+53,80);add('dependent2',t+53,65,(5*n+2,))
 def stamp():return (now()-start)*1000
 def gpu(slot,loops,count,b=0,kind="vision"):
  nonlocal alloc
  begin=stamp();g.run(slot,loops,count,b);alloc+=int(not pool)
  parts.append([kind,count,g.timing(),begin,stamp()])
 next_slot=0
 while True:
  t=stamp()
  while sample<duration*1000 and sample<=t:
   imu.append((sample,math.sin(sample*.001)));sample+=1
  while frames<tot and 1000*frames/hz<=t:
   ts=1000*frames/hz;frames+=1
   nearest=min(imu,key=lambda z:abs(z[0]-ts))
   sync.append(abs(nearest[0]-ts))
   if len(vis)>=8:
    if not on('latest'):drop+=1;continue
    vis.popleft();drop+=1
   k=1+next_slot*(1 if shared else 3);next_slot=(next_slot+1)%8
   g.frame(k,frames%256)
   if not shared:g.duplicate(k+1,k);g.duplicate(k+2,k)
   vis.append((ts,k))
  for n in range(cycles):
   base=n*5
   if t>=1000*n+53:
    for z in jobs[base:base+2]:
     if z['state']=='wait':
      if z['init'] and not on('cancel'):continue
      if z['init']:cancel+=1
      z['state']='invalid';events.append([round(t,2),'invalidate',n,z['name']])
   for i in (2,3,4):
    z=jobs[base+i]
    if z['state']=='ready' and (i==2 or jobs[base+i-1]['state']=='done'):
     z['state']='acting';z['end']=t+115
    if z['state']=='acting' and t>=z['end']:
     z['state']='done'
     if i==4:actions.append(t-1000*n-53)
  ready=[(j,z) for j,z in enumerate(jobs) if z['state']=='wait' and z['at']<=t and all(jobs[p]['state']=='done' for p in z['parents']) and (on('ahead') or j%5!=3 or jobs[j-1]['state']=='done')]
  if on('priority'):
   ready.sort(key=lambda pair:(pair[1]['name']!='new',pair[1]['at']))
  if on('latest'):
   while vis and (len(vis)>1 or t-vis[0][0]>1000/hz):
    vis.popleft();drop+=1
  if t>=duration*1000 and not vis and len(actions)==cycles and not bgleft and tbg>=duration*1000:break
  if t>duration*5000:raise RuntimeError('overload')
  if t>=tbg and tbg<duration*1000:
   bgleft+=36;tbg+=200
  if vis and (on('priority') or not ready or vis[0][0]<ready[0][1]['at']):
   ts,k=vis.popleft()
   for consumer in range(1 if merged else 3):gpu(k+(0 if shared else consumer),512,3)
   vout.append([ts,stamp()]);ages.append(stamp()-ts);continue
  if ready:
   j,z=ready[0]
   if not z['init']:
    z['init']=True
    budget=32 if on('budget') and (g.freegpu()<512*2**20 or int(t/1000)%2) else 64
    if mode!='mini' and cache.fetch('prefix',16,budget) and on('prefix'):z['left']-=16
    if mode not in ('lean','mini'):cache.fetch('context'+str(j//5%4),16,budget)
   work=min(z['left'],6) if on('slice') else z['left']
   gpu(0,1024,work,kind=z["name"]);z['left']-=work
   if not z['left']:
    end=stamp()
    if j%5<2 and end>1000*(j//5)+53:
     stale+=1;z['state']='invalid'
    else:z['state']='ready' if j%5>=2 else 'done'
    if z['name']=='new':changes.append(end-z['at'])
    events.append([round(end,2),z['name'],j,z['state']])
   continue
  if bgleft:
   work=min(bgleft,4) if on('bg') else bgleft
   gpu(0,512,work,1,"bg");bgleft-=work;bg+=work
   if bg>=36 and reg.active=='v1' and not reg.rollbacks:reg.activate('v2',True)
   if bg>=72:reg.monitor(False)
  else:time.sleep(.0003)
 elapsed=stamp();main=diff(basecpu);stop.set();power=send.get(timeout=10);monitor.join();jitter,migrations,tickstats=q.get();proc.join()
 assert len(changes)==cycles and len(ages)+drop==tot
 return dict(main=main,migrations=migrations,tickstats=tickstats,parts=parts,power=power,vout=vout,sync99=pct(sync,.99),mode=mode,hz=hz,frames=frames,processed=len(ages),discard=drop,on_time=round(100*sum(x<=1000/hz for x in ages)/tot,2),age99=pct(ages,.99),change95=pct(changes),chain95=pct(actions),cancel=cancel,stale=stale,bg=bg,elapsed=round(elapsed),alloc=alloc+int(pool),cache_hits=cache.hits,peak_cache=cache.peak,evictions=cache.evict,rollback=reg.rollbacks,jitter99=pct(jitter,.99),miss=sum(x>1 for x in jitter),rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,events=events,ages=ages,changes=changes,chains=actions)
if __name__=='__main__':print(json.dumps(bench(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))))

