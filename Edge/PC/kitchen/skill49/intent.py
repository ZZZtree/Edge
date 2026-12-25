import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill49')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'intent.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

system='你控制仿真右手，初始全张开。独立指定每根手指屈曲程度和拇指对掌角。伸=0度，半=30度，弯=60度。对掌为拇指转向其他指的旋转量。决定动作先后，同步或某组先动。只写控制参数。'
grammar='root ::= "拇指" f " 食指" f " 中指" f " 无名指" f " 小指" f " 对掌" ("0" | "45" | "80") " " ("同步" | "拇指先" | "四指先")\nf ::= "伸" | "半" | "弯"'
goals=[
 ['做一个抓的动作','做一个握的动作','做一个捏的动作','做一个三指捏的动作'],
 ['像爪子一样抓取','像握住圆柱把手一样包握','像捏一粒豆子一样精细对捏','像捏笔一样三指捏取'],
 ['五指都半弯成爪状，指尖向内','四根长指先弯曲包住物体，拇指随后对掌扣住','仅拇指与食指相向弯曲，拇指对掌，其余伸直','仅拇指食指中指相向屈曲，拇指对掌，其余伸直']]
try:
 for l,group in enumerate(goals):
  for c,u in enumerate(group):ask(l+1,c,system,u,grammar,['爪抓','包握','二指捏','三指捏'][c])
 for c,u in enumerate(['直立糖浆瓶，宽150厚81高204毫米','横放铝箔盒，长342宽56高56毫米','棉花糖，长56宽31高31毫米']):
  ask(4,c,'仅用右手拿起物品。根据尺寸选最合适的动作。',u,'root ::= "爪抓" | "包握" | "二指捏" | "三指捏" | "无法抓取"','物品选型')
  ask(5,c,system,'请稳稳拿起'+u,grammar,'物品直出')
finally:
 f.close();s.close();x.close()
