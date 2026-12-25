import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'stepasks.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6],saved=h.trace[5])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result
from tasks11 import objects
from itertools import combinations
grammar='root ::= "下降" | "抬升" | "左移" | "右移" | "松开" | "完成" | "握" finger\nfinger ::= '+' | '.join('"'+''.join(t)+'"' for n in range(1,6) for t in combinations('拇食中环小',n))
states=['手张开，在物体正上方悬空，物体在原处桌面。','手指张开，已在物体两侧对齐接触，物体在原处桌面。','手指已夹稳物体，物体还在原处桌面。','已抓稳并悬空，仍在原位置上方。','保持抓稳并悬空，已经移到右侧托盘正上方。','物体已放稳在右侧托盘底部，手仍然握紧。']
policy='右手机械臂控制。根据当前状态，仅给出下一步动作。可选左移、右移、抬升、下降、松开、握加要闭合的手指简称（拇食中环小任选组合）、完成。水平移动必须悬空。'
try:
 with (out/'steps.jsonl').open('w') as dest:
  for i,(name,shape,w,l) in enumerate(objects):
   for j in [1,3,0,5,2,4]:
    u=f'把{name}（{shape}，宽{w}毫米，长{l}毫米）放进右侧托盘并松手。当前状态：'+states[j]
    v=ask(3,i*6+j,policy,u,grammar,None)
    print(json.dumps(dict(i=i,item=name,stage=j,user=u,answer=v),ensure_ascii=False),file=dest,flush=True)
finally:f.close();s.close();x.close()
