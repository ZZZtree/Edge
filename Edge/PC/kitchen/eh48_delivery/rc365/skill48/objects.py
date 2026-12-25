import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill48')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'objects.jsonl').open('w')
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
 for c,desc in enumerate(['直立带盖糖浆瓶，宽150厚81高204毫米，质量67克','横放的长条铝箔盒，长342宽56高56毫米，质量107克','一颗棉花糖，长56宽31高31毫米，质量3.6克，易压坏']):
  user='桌面上有'+desc+'。请把它平稳拿起10厘米并保持。'
  system='你为仿真灵巧手规划动作。根据尺寸选择手数、接触部位、力度、参与施力的手指及动作顺序。力只取轻、中、重。列出完整动作，最后写结束。'
  grammar='root ::= ("单手" | "双手") " " ("顶部" | "中部" | "两端" | "底部") " " ("轻" | "中" | "重") " " digit ("、" digit){0,4} " " action (" " action){0,7} " 结束"\ndigit ::= "拇指" | "食指" | "中指" | "无名指" | "小指"\naction ::= "接近" | "张开" | "夹紧" | "检查接触" | "抬起" | "保持" | "松开"'
  ask(3,c,system,user,grammar,'接近后夹紧，检查接触后抬起并保持')
 for r in [json.loads(a) for a in (out/'gesture.jsonl').read_text().splitlines()]:
  sysmsg='将手势翻译成每根手指的状态。伸代表伸直，弯代表屈曲。对掌指拇指朝向其他手指。分开指食指和中指分别向两侧张开。'
  grammar='root ::= "拇指" f " 食指" f " 中指" f " 无名指" f " 小指" f " 对掌" b " 分开" b\nf ::= "伸" | "弯"\nb ::= "是" | "否"'
  ask(3+r['level'],r['case'],sysmsg,r['user'],grammar,r['expected'])
finally:
 f.close();s.close();x.close()
