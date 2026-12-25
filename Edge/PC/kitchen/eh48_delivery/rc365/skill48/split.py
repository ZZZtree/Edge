import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill48')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'split.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

try:
 data=[json.loads(a) for a in (out/'objects.jsonl').read_text().splitlines()][:3]
 for r in data:
  c=r['case'];u=r['user']
  ask(6,c,'根据物体大小选择接触方式。单手对指抓取适用夹距10至85毫米，双手从两侧夹持适用宽度145至180毫米。棱柱按短边或两端的实际尺寸判断。输出方式、接触位置与力度。',u,'root ::= ("单手两指捏" | "单手多指包握" | "双手侧夹" | "不可抓") " " ("顶部" | "中部" | "两端" | "底部") " " ("轻" | "中" | "重")','几何与受力检查')
  ask(7,c,'只规划拿起过程。初始手离物体较远且张开。可用原子动作有保持、检查接触、夹紧、松开、接近、抬起。按实际顺序输出完整动作列表，不能漏掉接触确认，末尾写结束。',u,'root ::= step (" " step){0,7} " 结束"\nstep ::= "接近" | "夹紧" | "检查接触" | "抬起" | "保持" | "松开"','接近 夹紧 检查接触 抬起 保持 结束')
 for c,obs in enumerate(['手离目标较远，手指张开','手已靠近物体两侧但还没闭合','已闭合，接触传感器数据尚未读取','已经确认夹持稳定，物体还在桌面','已握住并达到10厘米高度','检查发现没有接触到物体，手已经闭合']):
  ask(8,c,'只选择一步。可以接近、夹紧、检查接触、抬起、保持或张开重试。',data[c%3]['user']+' 当前状态：'+obs,'root ::= "接近" | "夹紧" | "检查接触" | "抬起" | "保持" | "张开重试"',['接近','夹紧','检查接触','抬起','保持','张开重试'][c])
finally:
 f.close();s.close();x.close()
