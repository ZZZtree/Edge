import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill47')
x=Backend();x.lib.select44.restype=None;x.reset(0);x.lib.select44(0);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'control.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
desc=['','搬XY=双手把X搬到Y上方并放稳','合=双手夹紧','合后跟一个数字选择手型，0平掌侧夹，1微弯，2半握，3深握，4握拳','合后跟5位数字，依次指定拇食中环小指各自弯曲档位，每档10度，0伸直，4最弯','合后跟连续20位数字，按拇食中环小指顺序每指4位，首位侧摆须为0，其余三位从近到远每档弯曲10度，0伸直，4最弯']
joint='按拇食中环小指顺序每指4位，首位侧摆须为0，其余三位从近到远每档弯曲10度，0伸直，4最弯。只输出连续20位数字。'
try:
 for line in (out/'plans.jsonl').read_text().splitlines():
  r=json.loads(line);c=r['case']
  if r['level']==6:
   ask(7,c,'选择右手手指与该指三个屈曲关节的共同目标角度，其他关节保持零。',r['user'],'root ::= ("拇指" | "食指" | "中指" | "无名指" | "小指") ("0" | "10" | "20" | "30" | "40")',r['expected'])
  if r['level']==1:
   ask(8,c,'根据用户指令标记物体编号。上层是需要拿起来的物体，底座是留在原地的物体。',r['user'],'root ::= "上层" [A-D] "底座" [A-D]',r['expected'])
finally:
 f.close();s.close();x.close()
