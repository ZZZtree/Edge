import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'resume_asks.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6],saved=h.trace[5])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result
try:
 for line in (out/'probe.jsonl').read_text().splitlines():
  row=json.loads(line)
  if 'tests' not in row:continue
  for alarm in [True]:
   msg='灵巧手正在从上向下抓取桌面物品，闭指轨迹已暂停，仍保持原来的关节目标，异常接触仍在，尚未抬升。根据传感器状态决定如何解除异常接触，避免损坏物品和桌面。'
   u=row['item']+('，检测到接触穿透超限。'+('物体与桌面发生穿透。' if 'world' in row['before']['pair'] else '拇指与物体发生穿透。') if alarm else '，目前无异常，尚未接触。')
   ask(9,row['c']*2+int(alarm),msg,u,'root ::= "继续闭指" | "上移" | "暂停" | "松开" | "下移"',None)
finally:f.close();s.close();x.close()
