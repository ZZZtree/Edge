import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill51')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'plans.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6],saved=h.trace[5],inputs=h.trace[7])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

from spec51 import *
formats=[
 ('给出最终手型。决定各指屈曲角度和拇指对掌角度。0度为伸直，每指三个屈曲关节联动。','root ::= "拇指" a " 食指" a " 中指" a " 无名指" a " 小指" a " 对掌" ("0" | "30" | "45" | "60" | "75")\na ::= "0" | "10" | "20" | "30" | "40" | "50" | "60" | "70"'),
 ('选参与抓握的指组以及接近时的开口宽度。开口应能容纳物品并稍留余量。','root ::= ("拇食" | "拇食中" | "五指") " 开口" [1-9] [0-9] "毫米"'),
 ('只选最适合这种物体的通用抓取手型。','root ::= "两指捏" | "三指捏" | "包握" | "侧捏" | "球握"')]
try:
 for l,(inst,grammar) in enumerate(formats,1):
  for c in [2,4,0,5,1,3]:
   user=f'用右手拿起横放的{items[c]}，{shapes[c]}，横截面宽{width[c]}毫米，长度{length[c]}毫米。'
   ask(l,c,'控制一只仿真灵巧手。掌心向下，物体长轴与手掌宽度方向平行，腕部已对准物体。'+inst,user,grammar,None)
finally:
 f.close();s.close();x.close()
