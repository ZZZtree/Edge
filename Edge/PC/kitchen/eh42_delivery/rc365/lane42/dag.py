"""Three-node planning DAG with symbolic state. Physical control is a separate load."""
from bench import *
from dataclasses import replace
@dataclass(frozen=True)
class Job:
 name:str
 src:str
 dst:str
 deps:tuple
 duration:int
 @property
 def reads(self):return (self.src,self.dst.removesuffix('顶面'))
 @property
 def output(self):return self.src+'→'+self.dst
 @property
 def goal(self):return '把'+self.src+('放进' if self.dst.endswith('槽') else '放到')+self.dst
a,b,c='一号包裹','二号包裹','三号包裹'
jobs=(Job('A',a,'收纳槽',(),1200),Job('B',c,b+'顶面',(),600),Job('C',a,c+'顶面',('A','B'),350))
def snap(world,job):return tuple((k,world[k]) for k in job.reads)
def plan(r,t,mode,changes,drift=False):
 s=r.s;s.abort=mode=='D';s.change('new','dag')
 state={a:'belt',b:'belt',c:'belt',a+'原位':'clear','收纳槽':'empty'}
 done=set();handles={};history=[];miss=0
 def offer(j,required=False):
  if not set(j.deps)<=done or j.name in handles:return
  with s.cv:
   if s.queued:return
   if not required and (r.x.low or s.paused):return
   now=ns()
   q=Request(s.task,s.rev,s.epoch,len(history),now,now+7_000_000_000,j.goal,','.join(j.deps) or 'return',snap(state,j),priority=int(required or j.name=='B'),read=j.reads,write=j.reads,skill='symbolic-gripper-v1')
   h=s.submit(q)
   if h.status!='rejected':
    handles[j.name]=h
    history.append(dict(id=h.id,job=j.name,rev=s.rev,goal=j.goal,ts=now,required=required))
 def prepare(first):
  offer(first)
  # A speculative queue entry is allowed only for noninterfering jobs.
  if not set(first.reads).intersection(jobs[1].reads):offer(jobs[1])
 startrev=s.rev
 wait(t);revtime=None
 if mode!='R':prepare(replace(jobs[0],dst=a+'原位') if changes else jobs[0])
 for i,ms in enumerate(changes):
  wait(t+ms*1_000_000);revtime=ns();s.change('replace');handles.clear()
  r.events.append(dict(event='replace',ts_ns=revtime,task_id=s.task,revision=s.rev,scene_epoch=s.epoch))
  if mode!='R':prepare(jobs[0] if i==len(changes)-1 else replace(jobs[0],src=(c if i%2==0 else b)))
 wait(t+500_000_000)
 commits=[];replan=None
 for j in jobs:
  start=ns()
  if j.name=='B' and drift:state[c]='shifted'
  if j.name not in handles:offer(j,True)
  h=handles[j.name];assert h.done.wait(9)
  if h.r.state!=snap(state,j):
   assert not s.commit(h,snap(state,j),j.output)
   del handles[j.name];miss+=1;offer(j,True);h=handles[j.name];assert h.done.wait(9)
  if not s.commit(h,snap(state,j),j.output):
   return dict(ok=False,error=[h.status,h.result,j.output],history=history,commits=commits,miss=miss,wall=(ns()-t)/1e6,replan=replan)
  assert h.r.revision==startrev+len(changes) and set(j.deps)<=done
  if j.name=='A' and revtime:replan=(h.end-revtime)/1e6
  activated=ns()
  commits.append(dict(job=j.name,id=h.id,at=activated,wait=(activated-start)/1e6,rev=h.r.revision,output=h.result))
  if j.name=='A' and mode!='R':offer(jobs[1])
  wait(activated+j.duration*1_000_000)
  if state[j.src]=='收纳槽':state['收纳槽']='empty'
  state[j.src]=j.dst
  if j.dst=='收纳槽':state[j.dst]=j.src
  s.log(h,'action_done',symbolic=True);done.add(j.name)
 return dict(ok=state[a]==c+'顶面' and state[c]==b+'顶面',commits=commits,history=history,miss=miss,wall=(ns()-t)/1e6,replan=replan)
def run(r,log,p,ix,changes,mode,drift=False):
 log.tag=f'dag-{ix}-{mode}';r.v.change('new');r.a.change('new')
 t=ns()+100_000_000
 ctrl=p.submit(control,t,416);v=p.submit(vision,r,log,t,125,'M',2,3);audio=p.submit(voice,r,t)
 row=plan(r,t,mode,changes,drift)
 lag=ctrl.result();data=v.result();speech=audio.result()
 log.flush(r,mode=mode,changes=changes,lag=lag,drift=drift,**row,**data,**speech)
 print('DAG',log.tag,changes,row['ok'],row.get('error'),row['miss'],round(row['wall']),row['replan'],data['skipped'],speech['match'],sum(x>10 for x in lag),flush=True)
def media_test(r,log):
 log.tag='media'
 val={}
 for via in (False,True,True,False):
  data=[];side=r.a.x;side.reset_voice();t=ns()
  for i in range(len(side.packets)):
   data.append(r.a.result(r.a.issue(i,ns(),())) if via else side.read_voice(i))
  val.setdefault('speech'+str(via),[]).append([(ns()-t)/1e6,[s for s in data if s]])
  for i in range(20):
   cam=i%2;t=ns()
   result=r.v.result(r.v.issue(i,t,(cam,'I',1))) if via else r.v.x.view(cam,i,0,'I',1)
   val.setdefault('yolo'+str(via),[]).append((ns()-t)/1e6)
   assert result[0]==r.labels[cam]
 log.flush(r,**val)
def faults(r,log):
 log.tag='faults'
 s=r.s;s.change('new','old');s.abort=True
 h=ask(s,0,jobs[0].goal);time.sleep(.08)
 q=ask(s,1,jobs[1].goal);assert s.poll(q)=='queued'
 old=ask(s,2,jobs[2].goal);assert old.status=='rejected'
 s.change('pause');assert s.poll(q)=='cancelled' and not s.release(q)
 s.change('resume');s.change('replace')
 assert h.done.wait(3) and not s.commit(h,('belt',),jobs[0].output)
 h=ask(s,3,jobs[2].goal);assert h.done.wait(5)
 assert s.poll(h)=='ready';s.change('reset')
 assert not s.commit(h,('belt',),jobs[2].output)
 # Force a revision while a camera request is between publication and device completion.
 v=r.v
 with r.x.serial[1]:
  h=v.issue(99,ns(),(0,'I',1))
  for _ in range(200):
   if v.poll(h)=='running':break
   time.sleep(.001)
  assert v.poll(h)=='running' and v.cancel(h)=='discard_only'
 assert h.done.wait(2) and h.status=='cancelled' and not v.release(h)
 assert not any(r.x.refs)
 log.flush(r,ok=True)
def main():
 log=Record(Path(sys.argv[1]));r=None
 timeline=[[],[280],[120,250,395],[],[390],[],[180,310,440]]
 orders=['RLD','LDR','DRL','DLR','LRD','RDL','LD']
 try:
  r=Rig();r.warm();log.manifest(r,scenario='DAG+media',orders=orders,timeline=timeline,jobs=[asdict(j) for j in jobs])
  faults(r,log);media_test(r,log)
  with ThreadPoolExecutor(3) as p:
   for i,order in enumerate(orders):
    for mode in order:run(r,log,p,i,timeline[i],mode)
   run(r,log,p,7,[],'D',True)
  release(r,log)
 finally:
  if r:r.close()
  log.close()
if __name__=='__main__':main()

