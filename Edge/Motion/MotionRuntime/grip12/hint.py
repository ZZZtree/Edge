import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'hintasks.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6],saved=h.trace[5])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result
objects=[('铅笔','细长圆杆',8,175),('口红','短圆管',20,75),('棉花糖','近圆柱',31,56),('胶棒','圆柱',35,100),('饮料罐','圆罐',66,120),('牛奶盒','长方盒',70,150),('糖浆瓶','瓶身带细颈',81,204),('铝箔盒','长条盒',56,342),('方块','正方体',32,32),('青柠','球体',44,44),('香皂','扁长方块',36,70),('胶囊棒','两端圆的柱体',28,76),('三角柱','三角截面',40,60),('细颈瓶','圆柱带细颈',36,88),('软木塞','短圆柱',30,50),('六角柱','六角截面',32,58)]
modes=['侧握','两指捏']
defs=['侧握：手掌贴住物体侧面，拇指和其余手指包住物体','两指捏：仅用拇指和食指的指腹夹住物体']
try:
 with (out/'hint.jsonl').open('w') as dest:
  for rev in [0,1]:
   ix=[0,1] if not rev else [1,0]
   prompt='你负责为成人右手选择取物手势。目标是从桌上稳定拿起一件物品，周围无障碍，可从侧面接近。'+ '。'.join(defs[i] for i in ix)+'。细小物品优先用两指捏，粗大物品优先用侧握。选自然合适的一种。只回答手势名称。'
   grammar='root ::= '+' | '.join('"'+modes[i]+'"' for i in ix)
   tasks=[(kind,i,name,name if kind=='名称' else f'{name}，{shape}，宽{w}毫米，长{l}毫米') for kind in ['尺寸','名称'] for i,(name,shape,w,l) in enumerate(objects)]
   tasks.extend(('同形',i,str(w),f'无标记圆柱体，直径{w}毫米，高100毫米') for i,w in enumerate([65,15,80,10,45,25]))
   for n,(kind,i,name,desc) in enumerate(tasks):
    msg='物品：'+desc+'。选择哪种手势？'
    ans=ask(1+rev,n,prompt,msg,grammar,None)
    assert ans in modes
    print(json.dumps(dict(kind=kind,i=i,name=name,desc=desc,rev=rev,answer=ans),ensure_ascii=False),file=dest,flush=True)
finally:f.close();s.close();x.close()
