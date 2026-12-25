from pressure_manager import Managed,C,AdmissionError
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
def trial(mode):
 latest=mode in 'CD'
 x.reset(2 if mode in 'BC' else 0)
 k.reset();k.state=[0,0,0,.36];k.d.joint('up').qpos[:]=.36
 for _ in range(30):k.step([0,0,.36,0])
 step=x.native(k)
 fifo=queue.Queue(192);finished=threading.Event();stop=threading.Event()
 seen=x.seq.copy();base=seen.copy()
 high=0;miss=0;mon=[];ages=[];delay=[];ctrl=[];out=[];speech=[];last=[-1,-1];points=[]
 def monitor():
  while not stop.is_set():
   mon.append([proc.memory_info().rss/1048576,proc.num_threads(),int(gpu.read_text())/10])
   stop.wait(.05)
 def source():
  nonlocal high,miss
  try:
   for i in range(450):
    pause(t0+i/150)
    for j in (0,1):
     if latest:
      if not x.publish(j,lambda a:np.copyto(a,images[j])):miss+=1
     else:
      try:fifo.put_nowait((i,j,images[j].copy()));high=max(high,fifo.qsize())
      except queue.Full:miss+=1
    delay.append(1000*(clock()-t0-i/150))
  finally:finished.set()
 def vision():
  if latest:
   while not finished.is_set() or seen!=x.seq:
    for j in (0,1):
     if x.seq[j]==seen[j]:continue
     label,(seq,_)=x.detect(j)
     seen[j]=seq;i=seq-base[j]-1
     assert label==labels[j]
     ages.append([i,j,1000*(clock()-t0-i/150)])
    if seen==x.seq:time.sleep(.0003)
  else:
   while not finished.is_set() or not fifo.empty():
    try:i,j,a=fifo.get(timeout=.004)
    except queue.Empty:continue
    assert x.frame(a)==labels[j]
    ages.append([i,j,1000*(clock()-t0-i/150)])
 def motion():
  for i in range(300):
   due=t0+i*.01;pause(due)
   step([0,0,.36,0]);ctrl.append((clock()-due)*1000)
 def language():
  pause(t0)
  for g in goals:out.append(ask(g))
 def audio():
  for i in range(3):
   pause(t0+i);t=clock();s=voice();speech.append([s,clock()-t])
 startcpu=time.process_time();t0=clock()+.12
 with ThreadPoolExecutor(6) as pool:
  monjob=pool.submit(monitor)
  jobs=[pool.submit(f) for f in (source,vision,motion,language,audio)]
  try:
   for fut in jobs:fut.result()
  finally:stop.set()
 end=clock()
 assert miss==0 or not latest
 assert out==['CB','AD','D3','A1'],out
 assert len(set(s[0] for s in speech))==1
 assert all(sum(z[1]==j for z in ages)>0 for j in (0,1))
 record=dict(mode=mode,elapsed=end-t0,cpu=time.process_time()-startcpu,ages=ages,delay=delay,ctrl=ctrl,controls=x.controls,frames=x.frames,plans=x.metrics,voice=speech,peak=high,rejected=miss,monitor=mon,stats=x.stats(),details=x.details())
 print('trial',mode,len(ages),round(np.percentile([z[-1] for z in ages],99),2),round(end-t0,2),out,record['stats'],flush=True)
 return record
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
 with open('rc365/pressure_runs.jsonl','w') as f:
  for m in 'ABCDDCBA':
   row=trial(m);print(json.dumps(row),file=f,flush=True)
   time.sleep(.3)
finally:
 if cam:cam.close()
 x.lib.speech_init(0);x.close()
