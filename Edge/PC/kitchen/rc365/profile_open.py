import json
from open_rig import *
from open_plan import plan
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
cam=mj.Renderer(k.m,height=540,width=960)
def draw():
 c=mj.MjvCamera();mj.mjv_defaultCamera(c)
 c.lookat[:]=[-4,-.05,1.05]
 c.distance=3.;c.elevation=-49;c.azimuth=90
 opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
 cam.update_scene(k.d,camera=c,scene_option=opt)
 return cam.render().copy()
draw()
names=[k.m.body(int(b)).name for b in k.m.geom_bodyid]
hand=np.array([x.startswith(('l_','r_')) for x in names])
def fast():
 g=k.d.contact.geom
 return {(names[a],names[b]) for a,b in g[hand[g].any(axis=1)]}
original=k.touch
step=k.step
def timer(fn,tag):
 def run(*args):
  t=clock();v=fn(*args);timings[tag].append(clock()-t);return v
 return run
def pending():
 return [plan(g,k.parts,k.slots) for g in queue]
plan(goal,k.parts,k.slots)
for idx,mode in enumerate('ABBA'):
 k.reset();k.state=[0,0,0,.36];k.d.joint('up').qpos[:]=.36
 for _ in range(100):step([0,0,.36,0])
 timings={s:[] for s in ['physics','touch','draw']}
 k.step=timer(step,'physics')
 k.touch=timer(original if mode=='A' else fast,'touch')
 assert original()==fast()
 readings.clear()
 st=clock();cpu=time.process_time()
 raw,ms=plan(goal,k.parts,k.slots)
 assert raw=='CB'
 start=clock()
 with ThreadPoolExecutor(1) as pool:
  future=pool.submit(pending) if mode=='B' else None
  result=k.move(2,'B',timer(draw,'draw'))
  ok,offset=k.stable(2,'B')
  end=clock()
  plans=future.result() if future else pending()
 finish=clock()
 a=np.array(readings)
 row=dict(mode=mode,idx=idx,plan=start-st,move=end-start,tail=finish-end,total=finish-st,cpu=time.process_time()-cpu,rss=a[:,0].max(),threads=a[:,1].max(),gpu=a[:,2].mean(),ok=bool(ok),off=offset.tolist(),contacts=result,plans=plans,**{s:[len(v),sum(v),np.percentile(v,95)*1000] for s,v in timings.items()})
 print('RESULT',json.dumps(row,default=float),flush=True)
cam.close()
