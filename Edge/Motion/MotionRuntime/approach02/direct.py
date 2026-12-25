import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
from drive import run
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'asks.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6],saved=h.trace[5])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

 return h.result

def decide(c,n,e,orders):
 msg='你控制手腕靠近目标。根据目标相对于手腕的各方向距离，每次只选一个还没到位的方向移动。距离超过21毫米走大步，9至21毫米走小步，8毫米内无需移动。'
 desc='，'.join(t+str(round(abs(v)))+'毫米' for t,v in zip(['右' if e[0]>=0 else '左','前' if e[1]>=0 else '后','上' if e[2]>=0 else '下'],e))
 return ask(1,c*20+n,msg,'目标在手腕的'+desc+'。下一步？','root ::= ("右" | "左" | "前" | "后" | "上" | "下") ("大步" | "小步") | "停止"',orders)
try:run('direct',decide)
finally:f.close();s.close();x.close()
