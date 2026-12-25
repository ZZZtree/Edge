import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill47')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'plans.jsonl').open('w')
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
 for c,(colors,goal,expected) in enumerate([('红绿黄蓝','将红色方块堆叠到绿色方块上面','AB'),('绿红蓝黄','将红色方块堆叠到绿色方块上面','BA'),('蓝黄绿红','将三角形块放在圆形块上面','CD'),('黄蓝红绿','把圆形块叠到三角形块上','DC')]):
  user='从左到右：'+'，'.join(a+b+d for a,b,d in zip('ABCD',colors,['正方形','正方形','三角形','圆形']))+'。'+goal
  for l in [1,2,3,4,5][c:]+[1,2,3,4,5][:c]:
   system='控制仿真双臂。空手在高处，物块宽约16厘米。规划完成任务并撤离的完整动作，用空格分隔。X和Y均是物体编号。'+desc[l]
   if l>1:system+='。其余可用动作：松=张开复原，移X=高处移至X上方，退=空手撤离，降=降至叠放高度，到X=空手接近X两侧，提=抬起。'
   action='"搬" [A-D] [A-D]' if l==1 else '"降" | "提" | "退" | "移" [A-D] | "到" [A-D] | "松" | "合"'+(' [0-4]{%d}'%[0,0,0,1,5,20][l] if l>2 else '')
   ask(l,c,system,user,'root ::= step (" " step){0,10} | "STOP"\nstep ::= '+action,expected)
 for c,(idx,v) in enumerate([(1,3),(4,2),(0,1),(2,4),(3,3),(1,1)]):
  e=['0000']*5;e[idx]='0'+str(v)*3
  ask(6,c,joint,'右手仅'+['拇','食','中','无名','小'][idx]+'指三个屈曲关节各弯曲'+str(10*v)+'度，其余关节归零。','root ::= [0-4]{20}',''.join(e))
finally:
 f.close();s.close();x.close()
