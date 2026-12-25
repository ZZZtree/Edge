import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'alt.jsonl').open('w')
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
 for line in (out/'reason.jsonl').read_text().splitlines():
  r=json.loads(line)
  if r['level']==1:
   ask(4,r['case'],'提取手腕移动指令，按左右、前后、上下顺序输出。未提到的轴填不动。单位毫米。',r['user'],'root ::= ("不动" | ("左" | "右") n) " " ("不动" | ("前" | "后") n) " " ("不动" | ("上" | "下") n)\nn ::= [123] "0"',r['expected'])
  if r['level']==3:
   ask(5,r['case'],'抽屉全关时开度0毫米，全开300毫米。根据指令输出完成后目标开度，单位毫米。',r['user'],'root ::= "0" | "50" | "100" | "150" | "200" | "250" | "300"',r['expected'])
finally:f.close();s.close();x.close()
