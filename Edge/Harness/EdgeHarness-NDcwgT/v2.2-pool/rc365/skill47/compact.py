import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill47')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'compact.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

import re,random
data=[json.loads(a) for a in (out/'stage.jsonl').read_text().splitlines()]
random.Random(47).shuffle(data)
try:
 for a in data:
  r=a['user']
  goal,rest=r.split('。已完成动作：')
  history,obs=rest.split('。物体中心毫米：')
  last=history.split('、')[-1]
  src=re.search('接近([ABCD])',history)
  state='空手在高处，尚未接近任何物体'
  if src:
   obj=src[1]
   state={'接近':'双手已在'+obj+'两侧，尚未夹紧','夹紧':'已夹紧'+obj+'，物体还在桌上','抬起':'已抓着'+obj+'升至高处，仍在原位置正上方','移至':'仍夹持'+obj+'，高处，'+last,'下降':'已降到放置高度，仍夹紧'+obj,'松开':'已放下'+obj+'并张开手，双手仍在物体两侧'}[last[:2]]
  system='仿真双臂只选下一动作。动作及条件如下。撤离用于放下后收手，下降用于到达目标正上方后，夹紧用于双手在物体两侧但没抓住时，抬起要求已夹紧且未离开桌面，松开要求降至放置高度，移至X上方要求物体已抬高，接近X用于开始时空手定位。'
  ask(10,a['case'],system,goal+'。此刻：'+state+'。接触手数：'+obs[-1],a['grammar'],a['expected'])
finally:
 f.close();s.close();x.close()
