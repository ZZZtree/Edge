import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill50')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'requests.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

from experiment50 import runset
phases={
'定位':('手还没接近。如果横向偏差的绝对值超出允许误差，先对齐，否则直接接近。','对齐 接近 停止'),
'合指':('浅合代表四指屈曲30度，深合代表40度。当前任务是稳定抓住刚性物体，用合适程度闭合。','浅合 深合 停止'),
'验抓':('只有拇指和至少一根其他手指同时接触时才能抬起。否则继续加深，若已到上限则松开。','抬起 加深 松开'),
'跟踪':('物体随手升高超过20毫米且双侧指组接触存在则继续，其余情况停止。','继续 停止')}
def policy(kind,obs,rule):
 inst,actions=phases[kind]
 return ask(1,len(s.events),'右手抓取控制，只选择下一步。'+inst,obs,'root ::= '+' | '.join('"'+v+'"' for v in actions.split()),rule)
try:runset('model',policy)
finally:f.close();s.close();x.close()
