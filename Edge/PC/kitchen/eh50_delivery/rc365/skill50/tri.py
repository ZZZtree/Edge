from station import *
import time
from PIL import Image
class Tri:
 def __init__(self,m,c):
  self.span=[432,405,270][c]
  m.vis.global_.orthographic=1;m.vis.global_.fovy=self.span/1000
  m.vis.map.znear=.001;m.vis.quality.offsamples=0
  self.opt=mj.MjvOption();self.opt.sitegroup[:]=0;self.opt.geomgroup[:]=[0,1,0,0,0,0]
  self.cams=[]
  for azi,elev in [(90,-35),(90,-90),(90,0)]:
   cam=mj.MjvCamera();cam.azimuth=azi;cam.elevation=elev;cam.distance=1.;cam.lookat[:]=[0,0,[.16,.10,.10][c] if elev!=-90 else 0];cam.orthographic=1
   self.cams.append(cam)
  self.r=mj.Renderer(m,height=270,width=360)
 def read(self,a,tag):
  m,d,b=a.m,a.d,a.b;start=time.monotonic()
  rr=self.r;boxes=[]
  for j,cam in enumerate(self.cams):
   rr.update_scene(d,camera=cam,scene_option=self.opt)
   rr.enable_segmentation_rendering()
   seg=rr.render();rr.disable_segmentation_rendering()
   ok=(seg[:,:,1]==mj.mjtObj.mjOBJ_GEOM)&(seg[:,:,0]>=0)
   mask=ok&(m.body_rootid[m.geom_bodyid[np.maximum(0,seg[:,:,0])]]==b)
   y,x=np.nonzero(mask)
   boxes.append(None if len(x)<6 else [int(x.min()),int(y.min()),int(x.max()),int(y.max()),len(x)])
   if tag:Image.fromarray(rr.render()).save(out/f'{tag}_{j}.jpg',quality=84)
  scale=self.span/270
  xs=[(v[0]+v[2]-359)*scale/2 for v in boxes if v]
  px=float(np.median(xs)) if xs else None
  side=boxes[2];top=boxes[1]
  return dict(boxes=boxes,x=round(px,2) if px!=None else None,y=round((269-top[1]-top[3])*scale/2,2) if top else None,z=round((269-side[1]-side[3])*scale/2,2) if side else None,ms=round((time.monotonic()-start)*1000,1))
 def close(self):self.r.close()

