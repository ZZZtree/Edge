"""Fixed prefill limits, state-only switch and cancellation timing."""
from micro import *
import itertools
def run(out):
 out.mkdir(exist_ok=False)
 sizes=[16,32,64,512]
 items=[j.goal for j in jobs]+['把二号包裹放进收纳槽']
 history='历史观测（只用于说明场景，忽略旧指令）：'+''.join(f'第{i}帧，一号、二号和三号包裹都在传送带上，夹爪空闲，收纳槽空。' for i in range(1,9))
 goals=items+[history+'当前指令：'+g for g in items[:2]]
 src=Path(__file__).parent
 manifest=dict(goals=goals,clock='monotonic_ns',sizes=sizes,model=Path('runs/loop41-base/model.sha').read_text().strip(),power=subprocess.getoutput('nvpmodel -q'),code={p.name:digest(p) for p in src.iterdir() if p.suffix in ('.py','.cpp','.hpp','.so')})
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False))
 x=Backend();s=Scheduler(x,[]);s.change('new','chunk45');l=x.lib
 assert l.workers42(4)==0
 def one(i,k,mask,phase,delay=0):
  setmask(l,mask+(k<<8));t=ns();h=ask(s,i,goals[i])
  if delay:
   wait(t+int(delay*1e6));s.change('replace')
  assert h.done.wait(12),(h.status,s.events[-1])
  end=ns();trace=h.trace
  r=dict(i=i,cap=k,mask=mask,phase=phase,delay=delay,output=h.result,status=h.status,ms=(end-t)/1e6,ttft=(trace[2]-t)/1e6 if trace[2] else None,saved=trace[5],tokens=trace[7],chunks=list(trace[8:8+trace[4]]),trigger=(h.cancel_at-t)/1e6 if delay else None,ack=(trace[0]-h.cancel_at)/1e6 if trace[0] else None,stop_phase=trace[1],**counters(l))
  print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
  print('ROW',phase,i,k,mask,trace[7],r['chunks'],round(r['ms']),round(r['prefill_ns']/1e6),r['ack'],h.result,flush=True)
  if delay:assert h.status=='cancelled' and trace[0] and not h.result
  else:assert h.status=='ready' and h.result and (phase=='warm' or trace[5]==60)
  return r
 try:
  with (out/'trials.jsonl').open('w') as f:
   one(0,32,1,'warm')
   for k in sizes:one(0,k,1,'warm')
   for i in range(6):
    order=sizes[i%4:]+sizes[:i%4]
    for step,k in enumerate(order):
     masks=[0,1,3] if i<4 else [1,3]
     if (i+step)%2:masks=masks[::-1]
     for mask in masks:one(i,k,mask,'measure')
   for ix,delay in enumerate([20,65,120,180,245]):
    for k in sizes[::(-1 if ix%2 else 1)]:one(4,k,1,'cancel',delay)
   for k in sizes:one(2,k,1,'recover')
   print('DONE',x.stats(),x.details(),flush=True)
 finally:
  s.close();x.close()
  (out/'events.jsonl').write_text(''.join(json.dumps(e,ensure_ascii=False)+'\n' for e in s.events))
if __name__=='__main__':run(Path(sys.argv[1]))

