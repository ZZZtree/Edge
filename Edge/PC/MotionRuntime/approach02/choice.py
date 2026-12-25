import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
from drive import run,directions
from grab import grab
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'choice_asks.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6],saved=h.trace[5])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result


def decide(c,n,e,orders):
 msg='你控制手腕到达目标，选择一个仍需移动的方向。已经对齐的轴不要再动，三个轴都对齐才能停。'
 desc='，'.join(axis+('已对齐' if abs(v)<=8 else '目标在'+directions[2*j+int(v<0)]+'方') for j,(axis,v) in enumerate(zip(['左右','前后','上下'],e)))
 raw=ask(4,c*20+n,msg,desc+'。往哪边移动？','root ::= "右" | "左" | "前" | "后" | "上" | "下" | "停止"',[s[0] for s in orders])
 return raw+('大步' if abs(e[directions.index(raw)//2])>21 else '小步') if raw in directions else '停止'
try:
 run('choice',decide,lambda a,cam,r:grab(a,cam,r,ask))
finally:f.close();s.close();x.close()
