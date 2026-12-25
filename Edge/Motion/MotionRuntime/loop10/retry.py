import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'retryasks.jsonl').open('w')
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
F=rows('feedback');U=rows('audit')
assert len(U)==len(F)==32
try:
 with (root/'retry.jsonl').open('w') as dest:
  for idx,(b,ym,k) in enumerate(states()):
   prev=F[idx];audit=U[idx]
   assert k['idx']==prev['meta']['idx']==audit['meta']['idx']
   hist=[];status=prev['status']
   tested={r['plan'] for r in prev['steps']}
   eligible=[{key:r[key] for key in ('plan','i','action','z','drift')} for r in audit['seq'] if r['reason']=='可执行' and r['plan'] not in tested]
   while status!='成功' and eligible:
    last=(hist[-1]['result'] if hist else prev['live']['status'] if prev['live'] else prev['steps'][-1]['reason'])
    message=f"{k['item']}，前次{last}。预演后仍保持双侧接触的候选："+"；".join(f"{v['plan']}升高{v['z']}毫米横移{v['drift']}毫米" for v in eligible)
    grammar='root ::= '+' | '.join('"'+v['plan']+'"' for v in eligible)
    plan=ask(6,idx*30+len(hist),'重新规划。选一个最有希望完成搬运的候选。优先升高接近50毫米和水平偏移小。',message,grammar,None)
    v=next(v for v in eligible if v['plan']==plan);eligible.remove(v)
    # Complete the entire motion in a clone before authorizing a live attempt.
    sim=attempt(b,ym,v['i'],v['action'],True)
    v['sim']=sim;v['result']=sim['status']
    u=plan+'，完整预演反馈：'+sim['status']+'。是否正式执行？'
    judge=ask(7,idx*30+len(hist),'成功则执行，失败则重试。',u,'root ::= "重试" | "执行"',None)
    v['judge']=judge
    if judge=='执行' and sim['status']=='成功':
     v['live']=attempt(b,ym,v['i'],v['action'],True)
     status=v['live']['status']
    hist.append(v)
   print(json.dumps(dict(idx=k['idx'],hist=hist,status=status),ensure_ascii=False),file=dest,flush=True)
   print('END',idx,status,flush=True)
finally:f.close();s.close();x.close()
