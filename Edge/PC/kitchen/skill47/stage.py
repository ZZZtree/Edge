import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill47')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'stage.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result
from skill_runtime import Job,Gate,compile_move
from physics import k,reset,rows
gate=Gate()
def episode(c):
 reset(c)
 scene=next(a['user'] for a in rows('second.jsonl') if a['case']==c)
 pair=['AB','BA','CD','DC'][c]
 seq=compile_move(pair)
 i,j=['ABCD'.index(a) for a in pair]
 x=k.pos(i)[0]+4;y=k.pos(j)[0]+4
 duration=[int(300+190*abs(x))+320,355,315,int(460+210*abs(y-x)),300,260,340]
 job=Job(str(c),frozenset(['L','R',*pair]),revision=gate.rev)
 assert gate.admit(job)=='start'
 n=0;step=k.step;hist=[];matches=[]
 def tick(p):
  nonlocal n
  if len(hist)<7 and n==sum(duration[:len(hist)]):
   hits={b[0] for pair0 in k.touch() if 'piece'+str(i) in pair0 for b in pair0 if b.startswith(('l_','r_'))}
   state='，'.join('ABCD'[a]+'='+str((k.pos(a)*1000).round().astype(int).tolist()) for a in range(4))
   user=scene+'。已完成动作：'+('、'.join(hist) or '无，双手在高处打开')+'。物体中心毫米：'+state+'。与被搬物接触的手数：'+str(len(hits))
   grammar='root ::= "松开" | "移至" [A-D] "上方" | "撤离" | "下降" | "接近" [A-D] | "抬起" | "夹紧" | "停止"'
   raw=ask(10,c*10+len(hist),'你控制双臂，按当前状态给出下一步，目标是完成堆叠且空手撤离。动作有接近物体、松开、下降、移至某物上方、抬起、撤离、夹紧、停止。接近只定位到两侧，夹紧才能拿起。',user,grammar,seq[len(hist)])
   matches.append(raw==seq[len(hist)])
   hist.append(seq[len(hist)])
  step(p);n+=1
 k.step=tick
 try:
  k.move(i,pair[1])
  ok=bool(k.stable(i,pair[1])[0]);assert len(hist)==7
  print('EPISODE',c,matches,gate.finish(job,ok),flush=True)
 finally:del k.step
try:
 for c in [0,2]:episode(c)
finally:
 f.close();s.close();x.close()
