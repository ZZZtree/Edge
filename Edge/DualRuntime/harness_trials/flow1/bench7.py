from infer7 import *
import time, json
for mode in ('fm','ppo'):
 a=[]
 for i in range(220):
  x=429+(i%12);y=91+(i%18)
  b=time.perf_counter()
  d=choose(x,y,int(y/10),mode)
  if i>=20:a.append(1000*(time.perf_counter()-b))
 print(mode,np.percentile(a,[50,95,99]))
