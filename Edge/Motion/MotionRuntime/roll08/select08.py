import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'asks.jsonl').open('w')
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
 with (out/'choice.jsonl').open('w') as dest:
  for l in (out/'pre.jsonl').read_text().splitlines():
   k=json.loads(l);idx=k['idx']
   ids=sorted(k['rank'][:3])
   j=ids[0] if ids else None
   if len(ids)>1:
    msg='从候选中选出最有希望稳定搬运的一个。预演手腕上抬50毫米。应保持夹持且物体随手上升接近50毫米，其次希望闭指过程中水平偏移小。仅输出编号。'
    desc=[]
    for n,i in enumerate(ids):
     r=k['seq'][i]
     desc.append(f"{n+1}号：物体升高{r['z']}毫米，{'仍夹住' if r['pair'] else '未夹住'}，水平偏移{r['drift']}毫米")
    grammar='root ::= '+' | '.join('"'+str(n+1)+'"' for n in range(len(ids)))
    ans=ask(1,idx,msg,'。'.join(desc),grammar,None)
    assert ans and 1<=int(ans)<=len(ids)
    j=ids[int(ans)-1]
   print(json.dumps(dict(idx=idx,ids=ids,j=j)),file=dest,flush=True)
finally:f.close();s.close();x.close()
