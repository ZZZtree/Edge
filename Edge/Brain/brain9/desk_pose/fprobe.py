from f2g_pose import PoseEstimator
from crowded import *
import torch
model=PoseEstimator('/dev/shm/edgepose/f2g-pose.pt')
o,b,i,a=sample(3)
w=World(o,b,i);w.vision='raw'
f=w.capture(w.d)
rgb,z,p,R,deg=f[1]
k=150/np.tan(np.deg2rad(deg/2))
for shape in [False,True]:
 t=time.monotonic()
 y=model.predict(rgb,z,[k,k,199.5,149.5],f.masks[1],1.,return_shape=shape)
 print(time.monotonic()-t,y['translation_m'],y['size_m'],y.keys(),flush=True)
w.close()
