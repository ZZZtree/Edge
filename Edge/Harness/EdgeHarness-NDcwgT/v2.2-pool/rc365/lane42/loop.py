import threading as th,time,json,ctypes as C,itertools
from dataclasses import dataclass,asdict
from live import prompt
from managed import Managed
ns=time.monotonic_ns
@dataclass(frozen=True)
class Request:
 task_id:str
 revision:int
 scene_epoch:int
 frame_seq:int
 captured_ns:int
 deadline_ns:int
 goal:str
 parent_id:str
 state:tuple
 held:str='empty'
 model:str='qwen35-9b-q4'
 skill:str='belt-v1'
 priority:int=1
 read:tuple=('parcel','slot','gripper')
 write:tuple=('parcel','slot')
 scratch_mib:int=128
 cancellable:bool=True
class Backend(Managed):
 def __init__(self):
  super().__init__(2)
  self.lib.create41.restype=C.c_void_p
  for f in (self.lib.cancel41,self.lib.destroy41):
   f.restype=None;f.argtypes=[C.c_void_p]
 def run(self,h):
  r=h.r
  msg,text,grammar,_=prompt(r.goal,['一号包裹','二号包裹','三号包裹'],['收纳'])
  prefix=f'<|im_start|>system\n{msg}<|im_end|>\n<|im_start|>'.encode()
  tail=f'user\n{text}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'.encode()
  if r.skill=='belt4-label':
   names='合拢 双手夹持 抬升 横移 旋转 下降 松开 撤手 打开冰箱 取物 搬运 关闭冰箱 红槽 蓝槽 绿槽'.split()
   prefix=('<|im_start|>system\n你负责仿真动作调度，按工单选择技能。可用：'+'、'.join(names)+'<|im_end|>\n<|im_start|>').encode()
   tail=f'user\n流水号{r.frame_seq}。执行工单：{r.goal}。从以下技能清单选出与本条指令相同的技能，只写名称。<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'.encode()
   grammar='root ::= '+' | '.join(json.dumps(n,ensure_ascii=False) for n in names)
  answer=C.create_string_buffer(4096);v=(C.c_double*11)()
  with self.lease(0),self.lock:
   h.leased=ns()
   rc=self.lib.ask41(h.flag,h.trace,prefix,tail,grammar.encode(),answer,v)
  if rc not in (0,41):raise RuntimeError('native '+str(rc))
  return answer.value.decode().strip()
class Handle:
 def __init__(self,r,ident):
  self.r=r;self.id=ident;self.status='queued';self.done=th.Event();self.flag=None
  self.trace=(C.c_int64*544)();self.cancelled='';self.result='';self.leased=0;self.start=0;self.end=0
  self.released=False;self.cancel_at=0;self.submitted=ns()
class Scheduler:
 def __init__(self,x,events,inline=False,abort=True):
  self.x=x;self.events=events;self.inline=inline;self.abort=abort
  self.cv=th.Condition();self.active=None;self.queued=None;self.closed=False;self.paused=False
  self.epoch=self.rev=0;self.task='';self.ids=itertools.count()
  self.worker=None if inline else th.Thread(target=self.work)
  if self.worker:self.worker.start()
 def capabilities(self):
  return dict(inflight=self.abort,steps=True,external=False,completion_event=False,prefix=True)
 def log(self,h,event,ts=None,**extra):
  self.events.append(dict(**asdict(h.r),request_id=h.id,stage='candidate' if h.r.priority==0 else 'required',event=event,ts_ns=ts or ns(),cancel_reason=h.cancelled,result=h.result,**extra))
 def valid(self,h):
  r=h.r
  return not(self.closed or self.paused or h.cancelled) and (r.task_id,r.revision,r.scene_epoch)==(self.task,self.rev,self.epoch) and ns()<r.deadline_ns
 def change(self,action,task=None):
  with self.cv:
   if action=='resume':self.paused=False;return
   if action=='reset':self.epoch+=1
   elif action in ('replace','pause','stop','new'):self.rev+=1
   else:raise ValueError(action)
   if task is not None:self.task=task
   self.paused=action in ('pause','stop')
   for h in (self.queued,self.active):
    if h:self.cancel(h,action)
 def cancel(self,h,reason='cancel'):
  with self.cv:
   if h.done.is_set():return 'finished'
   if h.cancelled:return 'requested'
   h.cancelled=reason;h.cancel_at=ns();self.log(h,'cancel_requested',h.cancel_at)
   if self.queued is h:
    self.queued=None;h.status='cancelled';self.log(h,'cancel_ack',where='queue');self.log(h,'discard');self.release(h);h.done.set();return 'removed'
   if self.abort and h.flag and h.r.cancellable:
    self.x.lib.cancel41(h.flag);return 'boundary'
   return 'discard_only'
 def submit(self,r):
  with self.cv:
   h=Handle(r,next(self.ids));self.log(h,'release',r.captured_ns)
   if not self.valid(h) or self.queued or (r.priority==0 and self.active and not self.active.cancelled):
    h.status='rejected';h.cancelled='invalid' if not self.valid(h) else 'capacity';self.log(h,'discard');h.done.set();return h
   h.flag=C.c_void_p(self.x.lib.create41());self.log(h,'enqueue')
   if not self.inline:
    self.queued=h;self.cv.notify();return h
   self.active=h
  self.execute(h);return h
 def execute(self,h):
  with self.cv:
   run=self.valid(h)
   if run:h.status='running';h.start=ns();self.log(h,'start',h.start)
  error=''
  try:
   if run:value=self.x.run(h)
  except Exception as e:error=repr(e)
  with self.cv:
   t=h.trace
   if t[2]:self.log(h,'first_token',t[2])
   if t[0]:self.log(h,'cancel_ack',t[0],where=['','prefill','decode','before_step'][t[1]])
   if run:self.log(h,'device_done',t[3] or ns(),blocks=list(t[8:8+t[4]]),saved=t[5],emitted=t[6],tokens=t[7],lease_ns=h.leased,error=error)
   h.end=ns()
   if error:h.status='failed'
   elif not run or not self.valid(h) or t[0]:h.status='expired' if h.end>=h.r.deadline_ns else 'cancelled'
   else:h.status='ready';h.result=value
   self.log(h,'ready' if h.status=='ready' else 'discard',status=h.status)
   self.active=None;self.release(h);h.done.set()
 def poll(self,h):
  with self.cv:return h.status
 def profile(self,h):
  with self.cv:return dict(state=h.status,start=h.start,end=h.end,ack=h.trace[0],cancel=h.cancel_at)
 def release(self,h):
  with self.cv:
   if h.released or (h.status in ('queued','running')):return False
   if h.flag:self.x.lib.destroy41(h.flag);h.flag=None
   h.released=True;self.log(h,'release_buffer');return True
 def commit(self,h,state,expected,held='empty'):
  with self.cv:
   if h.status!='ready' or not self.valid(h) or state!=h.r.state or held!=h.r.held or h.result!=expected:
    self.log(h,'discard',why='commit_guard');return False
   h.status='committed';self.log(h,'commit');return True
 def work(self):
  while True:
   with self.cv:
    self.cv.wait_for(lambda:self.queued or self.closed)
    if self.closed:return
    h=self.active=self.queued;self.queued=None
   self.execute(h)
 def close(self):
  self.change('stop')
  with self.cv:self.closed=True;self.cv.notify_all()
  if self.worker:self.worker.join()

