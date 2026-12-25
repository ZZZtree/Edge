import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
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
try:
 with (out/'pred.jsonl').open('w') as dest:
  for j,l in enumerate((out/'features.jsonl').read_text().splitlines()):
   r=json.loads(l)
   sysmsg='手腕已到位，手还张开。预测按计划抓取能否稳定抬升并搬运。坐标为右前上，单位毫米。手碰桌、物品压桌达到4毫米、缺少对向夹持、抓偏滑落都会失败。只输出执行或调整。'
   for level,key in [(1,'static_pred'),(2,'preview_pred')]:
    r[key]=ask(level,j,sysmsg,r['static']+('' if level==1 else r['preview']),'root ::= "执行" | "调整"',None)
   print(json.dumps(r,ensure_ascii=False),file=dest,flush=True)
finally:f.close();s.close();x.close()
