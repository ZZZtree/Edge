from live import Live,C,np,threading,time,Path
from contextlib import contextmanager
from collections import Counter,deque
import psutil,os
class AdmissionError(RuntimeError):pass
class Managed(Live):
 owner=threading.Lock()
 def __init__(self,mode=2,reserve=1536,idle=120):
  if not self.owner.acquire(False):raise RuntimeError('one Runtime per process')
  self.closed=False
  self.guard=threading.RLock();self.lock=threading.Lock();self.serial=[threading.Lock(),threading.Lock()]
  self.reserve=reserve;self.idle=idle;self.loaded=[False]*2;self.busy=[False]*2;self.used=[0.,0.]
  self.low=False;self.budget=128;self.events=Counter();self.history=deque(maxlen=256)
  self.refs=[0]*6;self.latest=[None,None];self.seq=[0,0];self.stamps=[None]*6
  self.slotlock=threading.Lock();self.exit=threading.Event()
  try:
   self.lib=l=C.CDLL(str(Path(__file__).with_name('libspeechbench.so').resolve()))
   l.pixels_eh.restype=C.c_void_p
   for f in ('start_eh','stop_eh','stats_eh','reset_eh','unload_eh','detail_eh'):getattr(l,f).restype=None
   l.start_eh(str(Path.home()/'models/qwen3.5-9b-q4_k_m.gguf').encode())
   self.buffers=[np.ctypeslib.as_array((C.c_uint8*(800*540*3)).from_address(l.pixels_eh(i))).reshape(540,800,3) for i in range(6)]
   super().reset(mode)
   self.poller=threading.Thread(target=self.watch,daemon=True);self.poller.start()
  except BaseException:
   self.owner.release();raise
 def reset(self,mode):
  with self.guard:
   if any(self.busy):raise RuntimeError('active requests')
   super().reset(mode)
   with self.slotlock:self.latest=[None,None]
 def headroom(self):
  a=(C.c_double*2)()
  if self.lib.memory_eh(a):raise AdmissionError('CUDA memory probe failed')
  avail=psutil.virtual_memory().available/1048576
  free=min(avail,a[0])
  self.history.append((round(time.monotonic(),2),round(a[0]),round(avail),round(free-self.reserve)))
  return free-self.reserve
 def _unload(self,i,trim=True):
  if self.busy[i]:return False
  if self.loaded[i] or (i==1 and trim):
   self.lib.unload_eh(i,trim)
   if self.loaded[i]:self.events['unload'+str(i)]+=1
   self.loaded[i]=False
  return True
 def unload(self,i,trim=True):
  with self.guard:
   if self.closed or i not in (0,1):return False
   return self._unload(i,trim)
 def apply_budget(self):
  if self.lib.budget_eh(self.budget):
   self.loaded[0]=False
   raise AdmissionError('无法调整模型上下文')
 def maintain(self):
  with self.guard:
   if self.closed:return
   free=self.headroom()
   self.low=free<(3072 if self.low else 2048)
   self.budget=0 if self.low else 128
   if not self.busy[0] and free>=256:self.apply_budget()
   for i in sorted(range(2),key=self.used.__getitem__):
    if self.loaded[i] and not self.busy[i] and (free<256 or time.monotonic()-self.used[i]>self.idle):
     self._unload(i);free=self.headroom()
 def watch(self):
  while not self.exit.wait(1):
   try:self.maintain()
   except AdmissionError:self.events['probe_errors']+=1
 @contextmanager
 def lease(self,i):
  with self.serial[i]:
   with self.guard:
    if self.closed:raise RuntimeError('closed')
    needed=(192,32)[i] if self.loaded[i] else (8192,512)[i]
    if self.headroom()<needed:
     if self.loaded[1-i] and not self.busy[1-i]:self._unload(1-i)
     if self.headroom()<needed:
      self.events['refused']+=1
      raise AdmissionError('可用内存低于保留水位，拒绝新推理')
    if not self.loaded[i]:
     if self.lib.load_eh(i):raise AdmissionError('模型加载失败')
     self.loaded[i]=True;self.events['load'+str(i)]+=1
    if not i:
     self.budget=0 if self.headroom()<(3072 if self.low else 2048) else 128
     self.apply_budget()
    self.busy[i]=True
   try:yield
   finally:
    with self.guard:self.busy[i]=False;self.used[i]=time.monotonic()
 def plan(self,*args,**kw):
  with self.lease(0):
   try:return super().plan(*args,**kw)
   finally:
    if len(self.metrics)>256:del self.metrics[:128]
 def publish(self,cam,fill):
  if cam not in (0,1):raise ValueError('camera')
  with self.slotlock:
   if self.closed:raise RuntimeError('closed')
   idx=next((i for i in range(cam*3,cam*3+3) if self.refs[i]==0 and i!=self.latest[cam]),None)
   if idx is None:self.events['dropped']+=1;return False
   self.refs[idx]=-1
  try:fill(self.buffers[idx])
  except BaseException:
   with self.slotlock:self.refs[idx]=0
   raise
  with self.slotlock:
   self.refs[idx]=0;self.latest[cam]=idx;self.seq[cam]+=1
   self.stamps[idx]=(self.seq[cam],time.monotonic_ns())
   self.events['published']+=1
  return True
 @contextmanager
 def read(self,cam):
  with self.slotlock:
   if self.closed or cam not in (0,1):raise RuntimeError('camera unavailable')
   i=self.latest[cam]
   if i is None:raise RuntimeError('no frame')
   self.refs[i]+=1
  try:
   view=self.buffers[i].view();view.flags.writeable=False
   yield i,view,self.stamps[i]
  finally:
   with self.slotlock:self.refs[i]-=1
 def detect(self,cam):
  with self.lease(1),self.read(cam) as (idx,_,stamp):
   t=time.perf_counter();label=self.lib.frame(idx)
   if label==-999:raise RuntimeError('vision job failed')
   self.frames.append((time.perf_counter()-t)*1000);self.events['detect'+str(cam)]+=1
   if len(self.frames)>4096:del self.frames[:2048]
   return label,stamp
 def frame(self,rgb):
  if not self.publish(0,lambda out:np.copyto(out,rgb)):raise RuntimeError('camera busy')
  self.events['compat_copies']+=1
  return self.detect(0)[0]
 def native(self,k):
  step=super().native(k)
  def run(x):
   step(x)
   if len(self.controls)>8192:del self.controls[:4096]
  return run
 def sample(self,ns):
  a=(C.c_double*6)()
  return None if self.lib.sample_eh(C.c_int64(ns),a) else tuple(a)
 def details(self):
  with self.guard:
   if self.closed:raise RuntimeError('closed')
   a=(C.c_double*12)();self.lib.detail_eh(a)
   return dict(zip('used peak alloc release device reserved kv samples ns qwen yolox context'.split(),map(int,a)),budget=self.budget,events=dict(self.events),available=round(self.headroom()))
 def close(self):
  with self.guard,self.slotlock:
   if self.closed:return
   if any(self.busy) or any(self.refs):raise RuntimeError('active leases')
   self.closed=True;self.exit.set()
  self.poller.join();self.buffers.clear();self.lib.stop_eh();self.owner.release()

