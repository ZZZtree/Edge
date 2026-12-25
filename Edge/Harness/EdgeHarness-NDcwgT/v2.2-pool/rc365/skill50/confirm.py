import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
from evidence import runset
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill50')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'confirm_steps.jsonl').open('w')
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
 if kind in ('定位','合指'):return rule
 opts=['抬起','松开'] if kind=='验抓' else ['继续','停止']
 instr='判断夹持，持续夹紧才允许抬起，夹空则松开。' if kind=='验抓' else '物体抬升超过20毫米且接触存在才允许继续，否则停止。'
 return ask(4,len(s.events),instr,obs,'root ::= '+' | '.join('"'+v+'"' for v in opts),rule)
try:
 runset('confirm',choose)
 runset('testconfirm',choose,[2],[-17,-7,6,15])
finally:f.close();s.close();x.close()
