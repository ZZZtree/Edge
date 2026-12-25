import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'reason.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

try:
 axes=['右','前','上'];neg=['左','后','下']
 poses=[(20,0,0),(-20,0,0),(0,30,0),(0,-30,0),(0,0,20),(0,0,-20),(20,-30,10),(-20,30,-10),(10,20,-30),(-30,-10,20),(0,0,0),(10,-10,-10)]
 for l in [1,2]:
  for c,diff in enumerate(poses):
   cur=[60,70,120];dst=[u+v for u,v in zip(cur,diff)]
   goal='目标抓取预备点相对手腕'+('、'.join(f'向{axes[i] if a>0 else neg[i]}{abs(a)}毫米' for i,a in enumerate(diff) if a) or '偏移为零') if l==1 else f'手腕当前位置{cur}，抓取预备点{dst}。'
   ask(l,c,'右、前、上为XYZ正向，单位毫米。要使手腕到达预备点，输出XYZ三个轴的有符号位移，不动填0。',goal,'root ::= n " " n " " n\nn ::= "0" | "-"? [123] "0"',diff)
 sysmsg='抽屉沿滑轨运动，拉使开度增加，推使开度减少。完全关闭为0毫米，全开300毫米。根据当前开度和用户要求，只输出推或拉及本次移动的毫米数，已到位输出保持。'
 for c,(now,user,ans) in enumerate([(0,'拉开150毫米','拉150'),(150,'向里推50毫米','推50'),(300,'关上抽屉','推300'),(0,'完全打开','拉300'),(100,'开到150毫米','拉50'),(200,'开到150毫米','推50'),(150,'开到一半','保持'),(250,'再往外拉50毫米','拉50'),(50,'推回去关严','推50'),(300,'留一半开口','推150'),(0,'保持关闭','保持'),(100,'再开大100毫米','拉100')]):
  ask(3,c,sysmsg,f'当前开度{now}毫米。{user}。','root ::= "保持" | ("推" | "拉") ("50" | "100" | "150" | "200" | "250" | "300")',ans)
finally:f.close();s.close();x.close()
