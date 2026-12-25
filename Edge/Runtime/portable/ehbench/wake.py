"""Single executor. Producer timestamps come from the monotonic replay clock."""
from ctypes import CDLL,c_void_p,c_size_t
from collections import OrderedDict,deque
import time,os,sys,json,resource,math,multiprocessing as mp
now=time.monotonic
def tick(start,duration,core,q):
 if core is not None:os.sched_setaffinity(0,{core})
 l=[];cpu=time.process_time();lead=float(os.environ.get("LEAD","0"))
 for n in range(duration*1000):
  t=start+n*.001
  if t>now():time.sleep(max(0,t-now()-lead))
  if lead:
   while now()<t:pass
  l.append((now()-t)*1000)
 q.put((l,time.process_time()-cpu))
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
 full=mode==2
 cores=sorted(os.sched_getaffinity(0))
 q=mp.Queue();start=now()+1.2
 proc=mp.Process(target=tick,args=(start,duration,cores[-1] if full else None,q));proc.start()
 if full:os.sched_setaffinity(0,cores[:-1])
 g=CDLL('./load.so');g.reserve.restype=c_void_p;g.release.argtypes=[c_void_p];g.freegpu.restype=c_size_t
 g.startgpu(1+8*(1 if mode else 3),mode);g.run(0,512,30,0)
 cache=Tier(g,mode);reg=Registry();sync=[];imu=deque(maxlen=256);sample=0
 assert now()<start
 time.sleep(max(0,start-now()))
 jobs=[];vis=deque();frames=drop=bg=alloc=cancel=stale=0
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
 def gpu(slot,loops,count,b=0):
  nonlocal alloc
  g.run(slot,loops,count,b);alloc+=int(not mode)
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
    if not full:drop+=1;continue
    vis.popleft();drop+=1
   k=1+next_slot*(1 if mode else 3);next_slot=(next_slot+1)%8
   g.frame(k,frames%256)
   if not mode:g.duplicate(k+1,k);g.duplicate(k+2,k)
   vis.append((ts,k))
  for n in range(cycles):
   base=n*5
   if t>=1000*n+53:
    for z in jobs[base:base+2]:
     if z['state']=='wait':
      if z['init']:cancel+=1
      z['state']='invalid';events.append([round(t,2),'invalidate',n,z['name']])
   for i in (2,3,4):
    z=jobs[base+i]
    if z['state']=='ready' and (i==2 or jobs[base+i-1]['state']=='done'):
     z['state']='acting';z['end']=t+115
    if z['state']=='acting' and t>=z['end']:
     z['state']='done'
     if i==4:actions.append(t-1000*n-53)
  ready=[(j,z) for j,z in enumerate(jobs) if z['state']=='wait' and z['at']<=t and all(jobs[p]['state']=='done' for p in z['parents']) and (full or j%5!=3 or jobs[j-1]['state']=='done')]
  if full:
   ready.sort(key=lambda pair:(pair[1]['name']!='new',pair[1]['at']))
   while vis and (len(vis)>1 or t-vis[0][0]>1000/hz):
    vis.popleft();drop+=1
  if t>=duration*1000 and not vis and len(actions)==cycles:break
  if t>duration*5000:raise RuntimeError('overload')
  if t>=tbg and tbg<duration*1000:
   bgleft+=36;tbg+=200
  if vis and (full or not ready or vis[0][0]<ready[0][1]['at']):
   ts,k=vis.popleft()
   for consumer in range(1 if mode else 3):gpu(k+consumer,512,3)
   ages.append(stamp()-ts);continue
  if ready:
   j,z=ready[0]
   if not z['init']:
    z['init']=True
    budget=32 if full and (g.freegpu()<512*2**20 or int(t/1000)%2) else 64
    if cache.fetch('prefix',16,budget):z['left']-=16
    cache.fetch('context'+str(j//5%4),16,budget)
   work=min(z['left'],6) if full else z['left']
   gpu(0,1024,work);z['left']-=work
   if not z['left']:
    end=stamp()
    if j%5<2 and end>1000*(j//5)+53:
     stale+=1;z['state']='invalid'
    else:z['state']='ready' if j%5>=2 else 'done'
    if z['name']=='new':changes.append(end-z['at'])
    events.append([round(end,2),z['name'],j,z['state']])
   continue
  if bgleft:
   work=min(bgleft,4) if full else bgleft
   gpu(0,512,work,1);bgleft-=work;bg+=work
   if bg>=36 and reg.active=='v1' and not reg.rollbacks:reg.activate('v2',True)
   if bg>=72:reg.monitor(False)
  else:time.sleep(.0003)
 elapsed=stamp();jitter,cpu=q.get();proc.join()
 assert len(changes)==cycles and len(ages)+drop==tot
 return dict(tick_cpu=round(100*cpu/duration,2),sync99=pct(sync,.99),mode=mode,hz=hz,frames=frames,processed=len(ages),discard=drop,on_time=round(100*sum(x<=1000/hz for x in ages)/tot,2),age99=pct(ages,.99),change95=pct(changes),chain95=pct(actions),cancel=cancel,stale=stale,bg=bg,elapsed=round(elapsed),alloc=alloc+int(bool(mode)),cache_hits=cache.hits,peak_cache=cache.peak,evictions=cache.evict,rollback=reg.rollbacks,jitter99=pct(jitter,.99),miss=sum(x>1 for x in jitter),rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,events=events,ages=ages,changes=changes,chains=actions)
if __name__=='__main__':print(json.dumps(bench(*map(int,sys.argv[1:]))))

