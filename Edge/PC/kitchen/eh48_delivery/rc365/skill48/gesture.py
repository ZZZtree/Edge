import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill48')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'gesture.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

pairs=[
 ('做一个五指张开的手势','伸直全部五指','00000'),
 ('握拳','弯曲所有五根手指','11111'),
 ('竖大拇指点赞','只伸直拇指，其他四指弯曲','01111'),
 ('用食指指向前方','只伸直食指，其他四指弯曲','10111'),
 ('比一个胜利的V字手势','伸直并分开食指和中指，其余三指弯曲','10011'),
 ('做打电话的手势，像老式听筒','伸直拇指和小指，另外三指弯曲','01110'),
 ('做一个OK手势','让拇指和食指指尖相碰，其他三指伸直','11000'),
 ('用中国常见的单手手势比数字三','伸直食指、中指和无名指，弯曲拇指和小指','10001')]
grammar='root ::= "拇指" flex " 食指" flex " 中指" flex " 无名指" flex " 小指" flex " 对掌" ("0" | "45" | "80") " 分开" ("是" | "否")\nflex ::= "0" | "30" | "60"'
system='你控制右手。根据用户要求独立决定五根手指的弯曲角。每指0为伸直，30为半弯，60为弯曲。对掌表示拇指往掌心旋转的角度。分开表示食指中指是否侧向分离。只输出五指角度、对掌角度和分开选项。'
try:
 for l in [1,2]:
  for c,(implicit,explicit,mask) in enumerate(pairs):
   ask(l,c,system,[implicit,explicit][l-1],grammar,mask)
finally:
 f.close();s.close();x.close()
