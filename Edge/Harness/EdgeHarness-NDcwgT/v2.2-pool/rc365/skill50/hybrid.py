import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
from servo50 import runset
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill50')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'hybrid_steps.jsonl').open('w')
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
 # Geometry alignment and finger setpoint are controller-owned.
 if kind in ('定位','合指'):return rule
 if kind=='验抓':
  state='拇指和其他手指都接触到目标，物体还在桌面' if '同时接触目标：是' in obs else '检查发现没有形成双侧夹持，手已经闭合'
 else:state=obs
 options=['接近','夹紧','检查接触','抬起','保持','张开重试'] if kind=='验抓' else ['继续','停止']
 msg='只选择一步。可以接近、夹紧、检查接触、抬起、保持或张开重试。' if kind=='验抓' else '若物体随手抬升超过20毫米且有双侧指组接触则继续，否则停止。'
 raw=ask(3,len(s.events),msg,'目标：拿起物品并保持。当前状态：'+state,'root ::= '+' | '.join('"'+v+'"' for v in options),rule)
 return '松开' if raw=='张开重试' else raw
try:
 runset('hybrid',choose)
 runset('testhybrid',choose,[2],[-17,-7,6,15])
finally:f.close();s.close();x.close()
