import sys,time,json
from pathlib import Path
sys.path.insert(0,'rc365/skill51')
from station09 import Station,build,np,mj,vec,tip,width,length,items
from PIL import Image
root=Path(__file__).parent/'results'
offset=np.array([-140,-22,155])
starts=[(44,-27,-38),(-42,36,-22),(28,48,-35),(-32,-45,-25),(37,24,-46),(-47,30,-39)]
class Camera:
 def __init__(self,m):
  m.vis.global_.orthographic=1;m.vis.global_.fovy=.36;m.vis.map.znear=.001;m.vis.quality.offsamples=0
  self.opt=mj.MjvOption();self.opt.sitegroup[:]=0;self.opt.geomgroup[:]=[1,1,0,0,0,0]
  self.cams=[]
  for azi,elev in [(90,0),(180,0),(90,-90)]:
   cam=mj.MjvCamera();cam.azimuth=azi;cam.elevation=elev;cam.distance=1;cam.lookat[:]=[0,0,.120 if elev!=-90 else 0];cam.orthographic=1
   self.cams.append(cam)
  self.r=mj.Renderer(m,height=240,width=320)
 def read(self,a,tag):
  m,d,b=a.m,a.d,a.b;rr=self.r;bb=[];t=time.monotonic()
  for j,cam in enumerate(self.cams):
   rr.update_scene(d,camera=cam,scene_option=self.opt)
   rr.enable_segmentation_rendering();seg=rr.render();rr.disable_segmentation_rendering()
   ok=(seg[:,:,1]==mj.mjtObj.mjOBJ_GEOM)&(seg[:,:,0]>=0)
   mask=ok&(m.body_rootid[m.geom_bodyid[np.maximum(0,seg[:,:,0])]]==b)
   y,x=np.nonzero(mask)
   if len(x)<4 and j<2:raise RuntimeError('occluded')
   if len(x)<4:bb.append(None)
   else:bb.append([(int(x.max())+int(x.min())-319)*.75,(239-int(y.max())-int(y.min()))*.75])
   if tag:Image.fromarray(rr.render()).save(root/f'{tag}_{j}.jpg',quality=82)
  xyz=np.array([bb[0][0],bb[1][0],120+(bb[0][1]+bb[1][1])/2])
  # Top view is a cross-check only, as fingers can occlude the object.
  return xyz,bb,round((time.monotonic()-t)*1000,1)
 def close(self):self.r.close()
def spawn(m,c,xyz):
 return Station(m,c,[-140,-22,35+width[c]/2-xyz[2]],xyz[:2])
def read(a,cam,tag):
 xyz,bb,ms=cam.read(a,tag)
 wrist=a.d.qpos[:3]*1000
 est=xyz+offset-wrist
 truth=a.d.xpos[a.b]*1000+offset-wrist
 return dict(est=est.round(2).tolist(),truth=truth.round(2).tolist(),mm=round(float(np.linalg.norm(truth)),2),boxes=bb,ms=ms,tag=tag)
if __name__=='__main__':
 for c,p in enumerate(starts):
  m=build(c);cam=Camera(m)
  try:print(c,read(spawn(m,c,p),cam,'check'+str(c)),flush=True)
  finally:cam.close()
