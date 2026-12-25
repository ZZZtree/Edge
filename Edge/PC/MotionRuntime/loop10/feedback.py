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
from controller import *
def fmt(a):return ['二指','三指','五指'][a[0]]+a[1]
def solve(b,ym,k,idx):
 opts={fmt((i,a)):(i,a) for i in range(3) for a in actions}
 desc=f"横放{k['item']}，宽{width[k['c']]}毫米，偏航{k['yaw']}度。"
 policy='你控制右手抓取桌面物品并搬运。选择指组和腕部动作预演。每次从同一张手状态出发，左右移5毫米，前后移8毫米，升高10毫米，降低5毫米，左转30度，右转负30度。若预演无碰撞且保持夹持、升高40到60毫米，选执行。否则换方案。压桌可抬高或改变手型，滑落可改指组、对中或旋转。'
 seq=[];last='';current=None;allowed=False;history=[]
 start=time.perf_counter()
 for turn in range(12):
  if len(seq)>=5 and not allowed:break
  choices=(['执行'] if seq else [])+list(opts)
  grammar='root ::= '+' | '.join('"'+z+'"' for z in choices)
  u=desc+('请选择首次方案。' if not seq else '记录：'+'；'.join(history)+'。'+last)
  ans=ask(2,idx*15+turn,policy,u,grammar,None)
  assert ans in choices,ans
  if ans=='执行':
   seq[-1]['approved']=True
   if allowed:
    i,a=current;wall=round((time.perf_counter()-start)*1000,1)
    run=attempt(b,ym,i,a,True)
    return dict(meta=k,steps=seq,live=run,status=run['status'],ms=wall)
   seq[-1]['blocked']=True
   if len(seq)>=5:break
   ans=ask(3,idx*15+turn,policy,desc+'当前无法放行，重新选方案。'+'；'.join(history), 'root ::= '+' | '.join('"'+z+'"' for z in opts),None)
  if len(seq)>=5:break
  i,a=current=opts.pop(ans)
  t=time.perf_counter();r=attempt(b,ym,i,a)
  r.update(plan=ans,i=i,action=a,approved=False,blocked=False,elapsed=round((time.perf_counter()-t)*1000,2))
  seq.append(r)
  allowed=r['reason']=='可执行'
  history.append(ans+'：'+(r['stop'] or ('保持接触' if r['pair'] else '已脱离'))+f"，升高{r['z']}毫米")
  last='现在执行还是换方案？'
 return dict(meta=k,steps=seq,live=None,status='未放行',ms=round((time.perf_counter()-start)*1000,1))
try:
 with (out/'feedback.jsonl').open('w') as dest:
  for idx,(b,ym,k) in enumerate(states()):
   result=solve(b,ym,k,idx)
   print(json.dumps(result,ensure_ascii=False),file=dest,flush=True)
   print('DONECASE',idx,k['idx'],k['item'],result['status'],[v['plan'] for v in result['steps']],flush=True)
finally:f.close();s.close();x.close()
