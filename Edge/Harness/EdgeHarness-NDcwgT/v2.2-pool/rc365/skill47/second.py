import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill47')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'second.jsonl').open('w')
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
 rows=[json.loads(line) for line in (out/'plans.jsonl').read_text().splitlines()]
 for r in sorted(rows,key=lambda r:(r['level'],r['case'])):
  l,c=r['level'],r['case']
  if l==6:continue
  user=r['user']
  if l==1:
   ask(1,c,'只执行一次搬运。输出搬XY，X是被抓物，Y是支撑物，均为物体编号。',user,'root ::= "搬" [A-D] [A-D] | "STOP"',r['expected'])
  elif l==2:
   ask(2,c,'双手初始张开。写出完成任务并撤离的最短完整计划，动作之间用空格，最后写结束。可用动作：松开、移至X上方、撤离、下降、接近X、抬起、夹紧。X为编号。',user,'root ::= step (" " step){0,10} " 结束" | "STOP"\nstep ::= "松开" | "移至" [A-D] "上方" | "撤离" | "下降" | "接近" [A-D] | "抬起" | "夹紧"',r['expected'])
  else:
   ask(l,c,'双臂即将从两侧夹持宽约16厘米的物体。选合适的对称手型，只输出合及手型数字。'+desc[l],user,'root ::= "合" [0-4]{%d}'%{3:1,4:5,5:20}[l],r['expected'])
finally:
 f.close();s.close();x.close()
