from whole import *
from PIL import Image
class Capture(Bench):
 def step(self,d,q,f):
  super().step(d,q,f)
  if getattr(self,'capture',False):
   self.tick+=1
   if self.tick in (900,2170,2770,3630):
    for name,dist in [('full',1.72),('hand',.57)]:
     cam=mj.MjvCamera();cam.distance=dist;cam.azimuth=135;cam.elevation=-20
     cam.lookat[:]=[.34,-.13,-.1] if name=='full' else [.54,-.42,-.142]
     self.video.update_scene(d,camera=cam)
     Image.fromarray(self.video.render()).save(root/f'results/{name}{self.tick}.jpg',quality=95)
b=Capture(4);r=rows[3]
try:
 b.reset(r);b.tick=0;b.capture=True
 b.m.vis.global_.offwidth=880;b.m.vis.global_.offheight=600
 with mj.Renderer(b.m,width=880,height=600) as b.video:
  for _ in range(20):b.step(b.d,b.start,np.zeros(20))
  b.tick=0
  z=b.run('A',b.observe(b.d),False);print(z['delta'],z['ok']);assert z['ok']
finally:b.close()

