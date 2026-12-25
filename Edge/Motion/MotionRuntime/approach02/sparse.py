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
f=(out/'sparse_asks.jsonl').open('w')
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
 msg='从用户列出的未完成方向中，原样选一个移动方向。'
 desc='、'.join(o[0] for o in orders)
 raw=ask(5,c*20+n,msg,'还需移动的方向：'+desc,'root ::= "右" | "左" | "前" | "后" | "上" | "下" | "停止"',[s[0] for s in orders])
 return raw+('大步' if abs(e[directions.index(raw)//2])>21 else '小步') if raw in directions else '停止'
try:
 run('sparse',decide,lambda a,cam,r:grab(a,cam,r,ask))
finally:f.close();s.close();x.close()
