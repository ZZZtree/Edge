import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill51')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'factor.jsonl').open('w')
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
 for l in [10,11,12]:
  for r in map(json.loads,(out/'plans.jsonl').read_text().splitlines()):
   if r['level']!=3 or r['case']<4:continue
   sysmsg,txt,g=r['system'],r['user'],r['grammar']
   if l==6:sysmsg='只提取指令中的物体摆放姿态。';g='root ::= "横放" | "直立"'
   if l==7:txt=txt.replace('横放的','')
   if l==8:g='root ::= "两指捏" | "三指捏" | "包握" | "侧握" | "侧捏" | "球握"';sysmsg+='侧握指从侧面以掌和多指环绕，侧捏指拇指压向食指侧面。'
   if l==9:sysmsg='判断单手拿起这个物体应使用哪些手指及接触部位，简短回答。';g='root ::= [^\\n]{1,45}'
   if l in (10,12):g='root ::= "两指捏" | "三指捏" | "包握" | "侧握" | "侧捏" | "球握"'
   if l==11:sysmsg+='侧握指从侧面以掌和多指环绕，侧捏指拇指压向食指侧面。'
   if l==12:sysmsg+='侧捏指拇指压向食指侧面。侧握指从侧面以掌和多指环绕。'
   ask(l,r['case'],sysmsg,txt,g,None)
finally:f.close();s.close();x.close()
