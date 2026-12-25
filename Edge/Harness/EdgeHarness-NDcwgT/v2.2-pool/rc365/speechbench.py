from speechmanager import Managed,C,AdmissionError
from open_rig import OpenStation,mj,np
import threading,psutil,time,json,queue,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
clock=time.perf_counter
proc=psutil.Process()
gpu=Path('/sys/devices/platform/bus@0/17000000.gpu/load')
goals=['把三角形块堆叠到圆形块上面','把正方形放在长方形上面','把长方形放到对应槽位','把正方形放进正方形槽']
def ask(g):return x.plan(g,k.parts,k.slots)[0]
def voice():
 buf=C.create_string_buffer(2048)
 assert x.lib.voice_eh(buf)==0
 return buf.value.decode()
def pause(t):time.sleep(max(0,t-clock()))
import wave
pcm=Path("command.pcm").read_bytes()
end=(np.flatnonzero(abs(np.frombuffer(pcm,dtype='<i2').astype(int))>400)[-1]+1)/16000
audio=pcm.ljust(133120,b'\0')*2
with wave.open('/dev/shm/stream.wav','wb') as w:
 w.setparams((1,2,16000,0,'NONE',''));w.writeframes(audio)
def trial(code):
 mode,packet=dict(A=(3,320),B=(3,40),C=(1,40),D=(4,40),E=(2,40),F=(0,40))[code]
 x.reset(mode);k.reset();k.state=[0,0,0,.36];k.d.joint('up').qpos[:]=.36
 for _ in range(30):k.step([0,0,.36,0])
 step=x.native(k)
 assert x.lib.stream_reset(1)==0
 frames=[];ctrl=[];pack=[];final=[];mon=[];plans=[]
 def speech():
  buf=C.create_string_buffer(2048)
  for i in range(0,len(audio),packet*32):
   data=audio[i:i+packet*32];due=t0+(i+len(data))/32000;pause(due);t=clock()
   assert x.lib.stream_feed(data,len(data),buf)==0
   z=clock();pack.append([(t-due)*1000,(z-due)*1000])
   s=json.loads(buf.value).get('text')
   if s:final.append([s,z-t0,(z-t0-len(final)*4.16-end)*1000])
 def vision():
  for i in range(250):
   due=t0+i/30;pause(due)
   assert x.frame(images[i%2])==labels[i%2]
   frames.append((clock()-due)*1000)
 def motion():
  for i in range(832):
   due=t0+i*.01;pause(due);step([0,0,.36,0]);ctrl.append((clock()-due)*1000)
 def lang():
  pause(t0)
  for g in goals*2:
   t=clock();r=ask(g);plans.append(dict(x.metrics[-1],id=r,start=t-t0,finish=clock()-t0))
 def monitor():
  pause(t0);a=time.process_time()
  for i in range(166):
   pause(t0+i*.05);mon.append([proc.memory_info().rss/1048576,int(gpu.read_text())/10])
  pause(t0+8.32);return (time.process_time()-a)/8.32
 t0=clock()+.1
 with ThreadPoolExecutor(5) as pool:
  jobs=[pool.submit(fn) for fn in (monitor,speech,vision,motion,lang)]
  cpu=[j.result() for j in jobs][0]
 x.lib.stream_reset(0)
 print('ROW',code,final,len(plans),plans[-1]['finish'],flush=True)
 return dict(code=code,packet=packet,frames=frames,ctrl=ctrl,pack=pack,final=final,mon=mon,plans=plans,cpu=cpu)

x=Managed();cam=None
try:
 k=OpenStation(8)
 cam=mj.Renderer(k.m,height=540,width=800);images=[]
 for angle in (90,114):
  c=mj.MjvCamera();mj.mjv_defaultCamera(c);c.lookat[:]=[-4,-.05,1.05];c.distance=3.;c.elevation=-49;c.azimuth=angle
  cam.update_scene(k.d,camera=c);images.append(cam.render().copy())
 cam.close();cam=None
 x.lib.speech_init.restype=None;x.lib.speech_init(1)
 print('voice',voice(),flush=True)
 for m in (0,2):
  x.reset(m);labels=[x.frame(a) for a in images]
  for g in goals:print('warm',ask(g),flush=True)
 with open('/dev/shm/voice.jsonl','w') as f:
  for m in 'FABCDEEDCBAF':
   print(json.dumps(trial(m)),file=f,flush=True)
finally:
 x.lib.stream_reset(0);x.lib.speech_init(0);x.close()
