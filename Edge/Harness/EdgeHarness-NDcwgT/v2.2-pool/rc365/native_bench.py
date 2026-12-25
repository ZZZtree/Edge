import json
from open_rig import *
from live import Live
import json
from concurrent.futures import ThreadPoolExecutor
import time,psutil,threading
clock=time.perf_counter
proc=psutil.Process()
goal='把三角形块堆叠到圆形块上面'
queue=['把正方形放在长方形上面','把长方形放到对应槽位','把正方形放进正方形槽']
gpu=rig.Path('/sys/devices/platform/bus@0/17000000.gpu/load')
def sample():
 while True:
  readings.append((proc.memory_info().rss/1048576,proc.num_threads(),int(gpu.read_text())/10 if gpu.exists() else -1))
  time.sleep(.1)
readings=[]
threading.Thread(target=sample,daemon=True).start()
k=OpenStation(8)
cam=mj.Renderer(k.m,height=540,width=800)
def draw():
 c=mj.MjvCamera();mj.mjv_defaultCamera(c)
 c.lookat[:]=[-4,-.05,1.05]
 c.distance=3.;c.elevation=-49;c.azimuth=90
 opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
 cam.update_scene(k.d,camera=c,scene_option=opt)
 return cam.render().copy()
initial=draw()
names=[k.m.body(int(b)).name for b in k.m.geom_bodyid]
hand=np.array([x.startswith(('l_','r_')) for x in names])
def fast():
 g=k.d.contact.geom
 return {(names[a],names[b]) for a,b in g[hand[g].any(axis=1)]}
original=k.touch
step=k.step
x=Live()
def pending():
 return [x.plan(g,k.parts,k.slots) for g in queue]
def feed(t):
 starts=[];lags=[]
 for n in range(125):
  due=t+n*.04
  time.sleep(max(0,due-clock()))
  x.frame(latest[0]);lags.append((clock()-due)*1000)
 return lags
for m in [0,2]:
 x.reset(m);x.frame(initial);x.plan(goal,k.parts,k.slots);pending()
for idx,m in enumerate([0,2,2,0]):
 k.reset();k.state=[0,0,0,.36];k.d.joint('up').qpos[:]=.36
 for _ in range(100):step([0,0,.36,0])
 x.reset(m);k.step=x.native(k);k.touch=fast if m else original
 latest=[draw()];renders=[];readings.clear()
 def show():
  t=clock();latest[0]=draw();renders.append(clock()-t)
 with ThreadPoolExecutor(2) as pool:
  start=clock();cpu=time.process_time()
  frames=pool.submit(feed,start)
  raw,ms=x.plan(goal,k.parts,k.slots)
  assert raw=='CB',raw
  t=clock()
  future=pool.submit(pending)
  contacts=k.move(2,'B',show)
  ok,offset=k.stable(2,'B');end=clock()
  plans=future.result();lags=frames.result()
 finish=clock()
 a=np.array(readings)
 row=dict(idx=idx,mode=m,plan=ms,move=end-t,total=finish-start,cpu=time.process_time()-cpu,rss=a[:,0].max(),threads=a[:,1].max(),gpu=a[:,2].mean(),ok=bool(ok),off=offset.tolist(),contacts=contacts,plans=plans,render=sum(renders),images=len(renders),metrics=x.metrics,stats=x.stats(),controls=x.controls,frames=x.frames,lags=lags)
 with open('rc365/native_results.jsonl','a') as f:print(json.dumps(row,default=float),file=f)
 print('RESULT',idx,m,ok,end-t,np.percentile(lags,99),x.stats(),flush=True)
cam.close();x.close()
