import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
from servo50 import runset
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill50')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'simple_steps.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

def choose(kind,obs,rule):
 if kind=='验抓':
  # Translate sensor fields, not the reference action, into a short observation.
  msg='已经夹住物品，物体还在桌面' if '同时接触目标：是' in obs else ('没有夹住物品，手已完全闭合' if '已到闭合上限' in obs else '只合了一半，还没有夹住物品')
  choices='抬起 加深 松开'
 elif kind=='跟踪':
  msg=obs;choices='继续 停止'
 elif kind=='定位':
  msg=obs;choices='接近 对齐 停止'
 else:msg=obs;choices='浅合 深合 停止'
 return ask(2,len(s.events),'右手要稳稳拿起物体。只选下一步动作。横向偏差超出允许误差时需要对齐。',msg,'root ::= '+' | '.join('"'+v+'"' for v in choices.split()),rule)
try:runset('simple',choose)
finally:f.close();s.close();x.close()
