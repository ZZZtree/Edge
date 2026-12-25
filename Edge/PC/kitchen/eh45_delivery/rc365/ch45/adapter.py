"""One bounded lane per backend. All use the same request and handle protocol."""
import sys,hashlib,json,os
from pathlib import Path
from loop import *
import numpy as np
sys.path.insert(1,str(Path(__file__).resolve().parent.parent))
from open_rig import OpenStation,mj
from collections import deque
def wait(t):
 dt=(t-ns())*1e-9
 if dt>0:time.sleep(dt)
def images():
 k=OpenStation(8)
 cam=mj.Renderer(k.m,height=540,width=800)
 try:
  data=[]
  for angle in (90,114):
   c=mj.MjvCamera();mj.mjv_defaultCamera(c);c.lookat[:]=[-4,-.05,1.05];c.distance=3.;c.elevation=-49;c.azimuth=angle
   cam.update_scene(k.d,camera=c);v=cam.render().copy();v.flags.writeable=False;data.append(v)
  assert not np.array_equal(*data)
  return data
 finally:cam.close()
class Side:
 def __init__(self,x,kind,frames):
  self.x=x;self.lib=l=x.lib;self.kind=kind;self.frames=frames;self.records=[]
  l.key_eh.restype=C.c_uint64;l.steps_eh.restype=l.duration_eh.restype=C.c_int64
  self.gpu=deque(maxlen=4)
  if kind=='vosk':
   self.pcm=Path('command.pcm').read_bytes().ljust(133120,b'\0')
   self.packets=[self.pcm[i:i+1280] for i in range(0,len(self.pcm),1280)]+[b'']
   self.reset_voice()
 def reset_voice(self):
  assert self.lib.init_speech(1)==0
  self.next=0
 def read_voice(self,i):
  if i!=self.next:raise ValueError('stream discontinuity, reset required')
  p=self.packets[i];buf=C.create_string_buffer(8192)
  if self.lib.audio_eh(p,len(p),buf):raise RuntimeError('audio')
  self.next+=1
  return json.loads(buf.value).get('text','')
 def view(self,cam,seq,version,mode,count):
  x=self.x;img=self.frames[cam];outputs=[];records=[]
  # Each batch is exactly one immutable capture. No reuse between batches.
  cache={}
  for consumer in range(count):
   if mode=='I' or not consumer:
    if not x.publish(cam,lambda dst:np.copyto(dst,img)):raise RuntimeError('no camera slot')
   with x.read(cam) as (idx,readonly,(serial,stamp)):
    assert not readonly.flags.writeable
    key=(cam,seq,version,serial,idx,'RGB-v1','full','yolox-s-82af5db3','top1')
    hit=mode in ('M','F') and key in cache
    start=ns()
    if not hit:
     with x.lease(1):
      label=self.lib.frame(idx)
      if label==-999:raise RuntimeError('YOLOX execution')
      value=(label,self.lib.key_eh())
      cache[key]=value
    else:value=cache[key]
    records.append([idx,serial,stamp,start,ns(),hit])
    outputs.append(value)
  self.records.append((cam,seq,records))
  return tuple(outputs)
 def run(self,h):
  h.leased=ns();r=h.r
  if self.kind=='vosk':return self.read_voice(r.frame_seq)
  cam,mode,count=r.state
  return self.view(cam,r.frame_seq,r.scene_epoch,mode,count)
class Lane(Scheduler):
 def __init__(self,side,events):
  super().__init__(side,events,abort=False)
  self.change('new',side.kind)
 def capabilities(self):
  return dict(inflight=False,steps=False,external=self.x.kind=='yolox',completion_event=False,prefix=False,stateful=self.x.kind=='vosk')
 def issue(self,i,t,state):
  return self.submit(Request(self.task,self.rev,self.epoch,i,t,t+2_000_000_000,self.task,'inputs',state,model=self.task,skill='stream' if self.task=='vosk' else 'detect',read=(self.task,),write=('result',),scratch_mib=32 if self.task=='vosk' else 4,cancellable=False))
 def result(self,h):
  if not h.done.wait(3) or self.poll(h)!='ready':raise RuntimeError((h.status,h.r,self.events[-3:]))
  with self.cv:
   if not self.valid(h):raise RuntimeError('stale media')
   return h.result
def ask(s,n,goal,t=None,priority=1,state=('belt',),parent='root'):
 t=t or ns()
 return s.submit(Request(s.task,s.rev,s.epoch,n,t,t+6_000_000_000,goal,parent,state,priority=priority))
class Rig:
 def __init__(self):
  self.events=[];self.frames=images();self.x=Backend()
  self.v=Lane(Side(self.x,'yolox',self.frames),self.events)
  self.a=Lane(Side(self.x,'vosk',None),self.events)
  self.s=Scheduler(self.x,self.events);self.s.change('new','planning')
 def close(self):
  for lane in [self.s,self.a,self.v]:lane.close()
  self.x.lib.init_speech(0);self.x.close()
 def warm(self):
  self.labels=[self.v.result(self.v.issue(0,ns(),(cam,'I',1)))[0] for cam in range(2)]
  h=ask(self.s,0,'把二号包裹放进收纳槽')
  assert h.done.wait(12) and h.result=='二号包裹→收纳槽',(h.status,h.result)
  self.s.change('new')
  self.text=[self.a.result(self.a.issue(i,ns(),())) for i in range(len(self.a.x.packets))]
  assert any(self.text)
  self.events.clear();self.v.x.records.clear()
  print('warm',self.labels,[t for t in self.text if t],self.x.details(),flush=True)

