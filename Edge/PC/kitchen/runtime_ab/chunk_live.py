import json,atexit
from live import Live
from open_rig import *
from concurrent.futures import ThreadPoolExecutor
import time
clock=time.perf_counter
x=Live()
atexit.register(x.close)
k=OpenStation(8)
cam=mj.Renderer(k.m,height=540,width=800)
c=mj.MjvCamera();mj.mjv_defaultCamera(c)
c.lookat[:]=[-4,-.05,1.05];c.distance=3.;c.elevation=-49;c.azimuth=90
opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
cam.update_scene(k.d,camera=c,scene_option=opt)
image=cam.render().copy()
cam.close()
def replay():
 t=clock();dt=[]
 for i in range(100):
  target=t+i*.04;time.sleep(max(0,target-clock()))
  x.frame(image);dt.append((clock()-target)*1000)
 return dt
goals=['把三角形块堆叠到圆形块上面','把正方形放在长方形上面','把长方形放到对应槽位','把正方形放进正方形槽']
for m in [3,1,2]:
 x.reset(m);x.frame(image)
 for g in goals:x.plan(g,k.parts,k.slots)
with ThreadPoolExecutor(1) as pool,open('rc365/chunk_live.jsonl','w') as f:
 for m in [3,1,2,2,1,3]:
  x.reset(m)
  future=pool.submit(replay)
  acts=[x.plan(g,k.parts,k.slots)[0] for g in goals]
  lags=future.result()
  print(json.dumps(dict(mode=m,lags=lags,plans=acts,metrics=x.metrics,stats=x.stats())),file=f,flush=True)
  print('micro',m,acts,np.percentile(lags,99))
atexit.unregister(x.close)
x.close()
