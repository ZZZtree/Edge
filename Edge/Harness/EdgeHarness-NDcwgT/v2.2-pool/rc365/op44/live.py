import ctypes as C,time,threading
from pathlib import Path
import json,numpy as np
def prompt(goal,parts,slots,state=None):
 msg='你是机器人规划器。输出最短的搬运步骤，每步格式为 被移动物体名称→目标位置，多个步骤用逗号分隔。物体顶面和槽是不同位置。只移动用户指定的物体，不移动支撑物。无法执行输出STOP。'
 targets=[s+'顶面' for s in parts]+[s+'槽' for s in slots]+[s+'原位' for s in parts]
 text='物体：'+str(parts)+' 可用目标：'+str(targets)+'。用户指令：'+goal
 choices=lambda items:' | '.join(json.dumps(x,ensure_ascii=False) for x in items)
 if state:text+=" 当前状态："+str(state)
 data=dict(messages=[dict(role='system',content=msg),dict(role='user',content=text)],grammar='root ::= "STOP" | pair ("," pair){0,7}\npair ::= ('+choices(parts)+') "→" ('+choices(targets)+')',temperature=0,max_tokens=120,chat_template_kwargs=dict(enable_thinking=False))

 return msg,text,data['grammar'],targets
callback=C.CFUNCTYPE(None)
class Live:
 def __init__(self,mode=2):
  self.lib=l=C.CDLL(str(Path(__file__).with_name('libeh_live.so').resolve()))
  l.start_eh.restype=l.stop_eh.restype=l.stats_eh.restype=l.reset_eh.restype=None
  l.start_eh(str(Path.home()/'models/qwen3.5-9b-q4_k_m.gguf').encode())
  self.lock=threading.Lock()
  self.reset(mode)
 def reset(self,mode):
  self.lib.reset_eh(mode);self.metrics=[];self.frames=[];self.controls=[];self.mode=mode
 def close(self):self.lib.stop_eh()
 def plan(self,goal,parts,slots,state=None):
  msg,text,grammar,targets=prompt(goal,parts,slots,state)
  prefix=f'<|im_start|>system\n{msg}<|im_end|>\n<|im_start|>'
  tail=f'user\n{text}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
  answer=C.create_string_buffer(4096);v=(C.c_double*11)()
  t=time.perf_counter()
  with self.lock:
   rc=self.lib.ask_eh(prefix.encode(),tail.encode(),grammar.encode(),answer,v)
  if rc:raise RuntimeError('plan error '+str(rc))
  ms=round(1000*(time.perf_counter()-t),3)
  raw=answer.value.decode().strip()
  self.metrics.append(dict(raw=raw,ms=ms,**dict(zip('ttft tokens saved blocks processed pf_yields decode_yields wait emitted small large'.split(),v))))
  if raw!='STOP':raw=','.join('ABCD'[parts.index(x)]+'ABCD12345678'[targets.index(y)] for x,y in (s.split('→') for s in raw.split(',')))
  return raw,ms
 def frame(self,rgb):
  assert rgb.shape==(540,800,3) and rgb.dtype==np.uint8 and rgb.flags.c_contiguous
  t=time.perf_counter();label=self.lib.frame(C.c_void_p(rgb.ctypes.data))
  if label==-999:raise RuntimeError('vision job failed')
  self.frames.append((time.perf_counter()-t)*1000)
  return label
 def native(self,k):
  d,m=k.d,k.m
  pm=C.c_void_p(m._address);pd=C.c_void_p(d._address)
  def run(x):
   t=time.perf_counter()
   d.ctrl[:]=np.clip(k.target+d.qfrc_bias[k.f]/m.actuator_gainprm[:,0],*m.actuator_ctrlrange.T)
   for name,value in zip(("rail","side","up","yaw"),x):
    r=d.joint(name);kp,kd=(900,80) if name=="yaw" else (18000,1050)
    r.qfrc_applied[:]=r.qfrc_bias+np.clip(kp*(value-r.qpos)-kd*r.qvel,-220,220)
   if self.lib.integrate(pm,pd):raise RuntimeError('physics job failed')
   if np.any(d.warning.number):raise RuntimeError('physics warning')
   self.controls.append((time.perf_counter()-t)*1000)
  return run
 def wrap(self,step):
  def run(x):
   errors=[]
   @callback
   def cb():
    try:step(x)
    except BaseException as e:errors.append(e)
   t=time.perf_counter()
   if self.lib.motor(cb):raise RuntimeError('control job failed')
   if errors:raise errors[0]
   self.controls.append((time.perf_counter()-t)*1000)
  return run
 def stats(self):
  a=(C.c_double*8)();self.lib.stats_eh(a)
  return dict(zip('completed granted returned contention cpu_peak gpu_peak deadline_misses live'.split(),a))
if __name__=='__main__':
 x=Live()
 try:
  for m in [0,1,2]:
   x.reset(m);x.wrap(lambda v:None)(0);x.frame(np.zeros((540,800,3),np.uint8))
   for g in ['把三角形块堆叠到圆形块上面','把正方形放在长方形上面']:
    print(x.plan(g,['正方形','圆形','三角形','长方形'],['正方形','三角形','长方形','圆形']),x.metrics[-1])
   print(x.stats())
 finally:x.close()
