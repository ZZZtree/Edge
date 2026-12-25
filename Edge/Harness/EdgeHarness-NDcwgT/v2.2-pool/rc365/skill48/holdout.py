import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill48')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'holdout.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

import random
cases=[
 ('接近',['手掌打开，距离物品还有一段距离','机械手已张开，悬在目标的上方，尚未靠拢','空手打开且与目标相距30厘米']),
 ('夹紧',['手已经就位，掌心朝向目标，手指仍张开','目标在两掌之间，尚未施力','手已分别停在物品左右，手掌仍是打开的']),
 ('检查接触',['两掌刚刚收拢，触觉读数未知','刚执行完抓取，还没有确认是否抓牢','闭合完成，等待获取压力数据']),
 ('抬起',['物体已被牢牢夹住，仍放在台面上','两手都能感到稳定的压力，物体还未离开桌面','夹持稳定，当前物体高度变化0毫米']),
 ('保持',['已经稳稳拿到指定高度','离台面正好十厘米，目标没有滑动','当前提升量100毫米，已经达到指定位置']),
 ('张开重试',['手已合上，两个掌心的压力都为零，物体还在原地','抓空了，物品在手外面，手指处于闭合状态','已经合拢但触觉确认没有碰到目标'])]
r=[json.loads(a) for a in (out/'split.jsonl').read_text().splitlines()][-1]
jobs=[(i*3+j,t,p) for i,(t,allp) in enumerate(cases) for j,p in enumerate(allp)]
random.Random(482).shuffle(jobs)
try:
 for c,t,p in jobs:ask(11,c,r['system'],'目标：拿起物品并保持。当前状态：'+p,r['grammar'],t)
finally:
 f.close();s.close();x.close()
