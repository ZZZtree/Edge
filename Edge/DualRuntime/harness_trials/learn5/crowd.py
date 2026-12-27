from evalnet import *
for i in range(4000,4030):
 y=reset(i);b=clock();ims=rig.snap();ms=(clock()-b)*1000
 for mode in np.roll(modes,i%5).tolist():
  t=clock();a=policy(mode,ims);dt=(clock()-t)*1000
  if i>=3000:print(json.dumps([i,mode,ms,dt,y,a]))
rig.rr.close()
