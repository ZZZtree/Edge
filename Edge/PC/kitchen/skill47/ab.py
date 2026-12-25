import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill47')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'ab.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
try:
 def read(name):return [json.loads(a) for a in (out/(name+'.jsonl')).read_text().splitlines()]
 a=[r for r in read('sparse') if r['level']==7]
 b=read('named')[:6]
 dense=[r for r in read('plans') if r['level']==6]
 for c,(old,new) in enumerate(zip(a,b)):
  assert old['user']==new['user']
  for n in [(c+j)%4 for j in range(4)]:
   sysmsg=[old,new][n//2]['system']
   gram=[old,new][n%2]['grammar']
   ask(11+n,c,sysmsg,new['user'],gram,new['expected'])
  r=dense[c];ask(15,c,r['system'],r['user'],r['grammar'],r['expected'])
 for r in read('second'):
  if r['level']<3:ask(r['level'],r['case'],r['system'],r['user'],r['grammar'],r['expected'])
finally:
 f.close();s.close();x.close()
