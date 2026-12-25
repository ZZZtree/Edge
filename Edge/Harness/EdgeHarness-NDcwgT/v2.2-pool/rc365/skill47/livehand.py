import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill47')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'livehand.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

from skill_runtime import Job,Gate,expand
from physics import k,hands,radians,rows,reset,np
import re
def process(r):
 raw=ask(9,r['case'],r['system'],r['user'],r['grammar'],r['expected'])
 name=re.findall('拇指|食指|中指|无名指|小指',r['user'])
 angle=re.findall('[0-9]+度',r['user'])
 if len(name)!=1 or len(angle)!=1 or raw!=name[0]+angle[0]:return None
 return np.r_[np.zeros(20),radians(expand(raw))]
def drive(dest,ticks):
 start=k.target[hands].copy()
 for n in range(1,ticks+1):
  v=min(1,n/100)
  k.target[hands]=start+(dest-start)*v*v*(3-2*v)
  k.step([0,0,.36,0])
def measure(dest):return float(np.max(abs(k.d.qpos[k.q[hands]]-dest)))
try:
 rr=rows('named.jsonl')
 for idx,(a,b) in enumerate([(0,1),(6,8),(9,7)]):
  reset(idx)
  gate=Gate()
  old=Job('old',frozenset(['R']))
  new=Job('new',old.resources,revision=1)
  s.change('new','episode'+str(idx))
  p=process(rr[a])
  if p is None:print('REJECT',idx,a);continue
  assert gate.admit(old)=='start'
  drive(p,50)
  mid=k.target[hands].copy()
  assert gate.change()==('old',)
  s.change('replace')
  assert gate.admit(new)=='busy'
  drive(mid,70)
  assert measure(mid)<.1
  assert not gate.finish(old,True)
  assert gate.admit(old)=='stale'
  q=process(rr[b])
  if q is None:print('REJECT',idx,b);continue
  assert gate.admit(new)=='start'
  drive(q,200)
  err=measure(q)
  print('SWITCH',idx,a,b,gate.finish(new,err<.1),err,measure(p),sorted(gate.done),flush=True)
finally:
 f.close();s.close();x.close()
