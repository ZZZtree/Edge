import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill47')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'named.jsonl').open('w')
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
 for c,(idx,v) in enumerate([(1,3),(4,2),(0,1),(2,4),(3,3),(1,1),(4,4),(3,1),(2,2),(0,3)]):
  e=['0000']*5;e[idx]='0'+str(v)*3
  finger=['拇指','食指','中指','无名指','小指'][idx]
  system='你是指令提取器，原样提取用户指定的手指名称和角度。输出格式为手指名称加阿拉伯数字加度。'
  user='右手仅'+finger+'三个屈曲关节各弯曲'+str(10*v)+'度，其余关节归零。' if c<6 else '请让右手的'+finger+'弯曲'+str(v*10)+'度。'
  ask(9,c,system,user,'root ::= ("拇指" | "食指" | "中指" | "无名指" | "小指") ("0" | "10" | "20" | "30" | "40") "度"',''.join(e))
finally:
 f.close();s.close();x.close()
