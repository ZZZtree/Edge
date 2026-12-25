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
f=(out/'axis_asks.jsonl').open('w')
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
 i=max(range(3),key=lambda j:abs(e[j]))
 side=directions[2*i+int(e[i]<0)]
 msg='只调整偏差最大的那一轴。手要朝目标移动。回答移动方向，不能带其他文字。'
 raw=ask(2,c*20+n,msg,'目标在手的'+side+'方，手应该往哪边走？','root ::= "右" | "左" | "前" | "后" | "上" | "下" | "停止"',side)
 return raw+('大步' if abs(e[i])>21 else '小步') if raw in directions else '停止'
try:
 run('axis',decide,lambda a,cam,r:grab(a,cam,r,ask))
finally:f.close();s.close();x.close()
