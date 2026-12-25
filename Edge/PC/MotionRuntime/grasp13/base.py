import sys,time,json
from pathlib import Path
sys.path.insert(0,'rc365/skill51')
from station13 import Station,build,np,mj,vec,tip,width,length,items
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
  m,d,b=a.m,a.d,a.b;rr=self.r;bb=[];self.dims=[];t=time.monotonic()
  for j,cam in enumerate(self.cams):
   rr.update_scene(d,camera=cam,scene_option=self.opt)
   rr.enable_segmentation_rendering();seg=rr.render();rr.disable_segmentation_rendering()
   ok=(seg[:,:,1]==mj.mjtObj.mjOBJ_GEOM)&(seg[:,:,0]>=0)
   mask=ok&(m.body_rootid[m.geom_bodyid[np.maximum(0,seg[:,:,0])]]==b)
   y,x=np.nonzero(mask)
   self.dims.append([float(np.ptp(x)+1)*1.5,float(np.ptp(y)+1)*1.5] if len(x)>3 else None)
   if len(x)<4 and j<2:raise RuntimeError('occluded')
   if len(x)<4:bb.append(None)
   else:bb.append([(int(x.max())+int(x.min())-319)*.75,(239-int(y.max())-int(y.min()))*.75])
   if tag:Image.fromarray(rr.render()).save(root/f'{tag}_{j}.jpg',quality=82)
  self.wh=[(float(x.max()-x.min()+1)*1.5,float(y.max()-y.min()+1)*1.5)]
  xyz=np.array([bb[0][0],bb[1][0],120+(bb[0][1]+bb[1][1])/2])
  # Top view is a cross-check only, as fingers can occlude the object.
  return xyz,bb,round((time.monotonic()-t)*1000,1)
 def close(self):self.r.close()

from hand13 import bottom,names
import copy
def dup(b):
 a=copy.copy(b);a.d=copy.copy(b.d);a.trace=[];a.peak=b.peak.copy();return a
def ok(h,side):
 return 'tf' in h and (bool(set(h)&{'if','mf','rf','lf'}) if side else 'if' in h)
def hold(a,side):
 return len(a.trace)>=41 and all(90<=z<=110 for z,h in a.trace[-41:]) and sum(ok(h,side) for z,h in a.trace[-41:])>=39
def orient(c,up,yaw):
 u=np.deg2rad(yaw+(0 if up or c==6 else 90))/2
 q=np.array([np.cos(u),0,0,np.sin(u)])
 if up and c in [0,1,3,4,5,7,13,14,15]:
  mj.mju_mulQuat(q,q.copy(),np.array([2**-.5,0,-2**-.5,0]))
  return q,length[c]/2
 if c==6 and not up:mj.mju_mulQuat(q,q.copy(),np.array([.5,-.5,-.5,-.5]))
 return q,(101.945 if up and c==6 else bottom[c])
def start(m,c,up,yaw,x,y):
 a=Station(m,c,[-140,-40,270],(x,y),rot=orient(c,up,yaw))
 a.move(150)
 a.peak=[0.,0.,0.];a.cross=0;a.branch=True;a.stop='';a.desk=0
 return a
def run(b,side,target,cmd,film=False,preview=False):
 a=dup(b);t=time.monotonic();p=a.d.xpos[a.b].copy()
 if film:a.video=[(0,a.d.qpos.copy(),0)]
 a.move(620,np.array(target)-a.pos*1000,vec([0,0,0,0,0,45]))
 if not a.stop:a.move(500,cmd=vec(cmd))
 if not a.stop:a.move(100)
 hits=a.trace[-1][1]
 if not a.stop and not ok(hits,side):a.stop='未夹持'
 rec=dict(touch=hits,xy=round(float(np.linalg.norm((a.d.xpos[a.b]-p)[:2])*1000),2))
 if not a.stop:
  if preview:a.cut=250
  a.move(500,[0,0,100])
 if preview:
  rec.update(pass0=bool(not a.stop and ok(a.trace[-1][1],side) and 40<=a.trace[-1][0]<=60))
 else:
  if not a.stop:a.move(205)
  if not a.stop and not hold(a,side):a.stop='抬升失败'
  if not a.stop:
   xy=a.d.xpos[a.b,:2].copy()
   a.move(600,[100,0,0])
   if not a.stop:a.move(205)
   rec['err']=round(float(np.linalg.norm((a.d.xpos[a.b,:2]-xy)*1000-[100,0])),2)
   if not a.stop and (not hold(a,side) or rec['err']>15 or min(z for z,h in a.trace[-161:])<90):a.stop='搬运失败'
 rec.update(z=float(a.trace[-1][0]),status=a.stop or ('预演' if preview else '成功'),peak=np.round(a.peak,3).tolist(),goal=round(float(np.linalg.norm((a.d.xpos[a.b,:2]-p[:2])*1000-[100,0])),2),ms=round((time.monotonic()-t)*1000,2))
 return (rec,a.video) if film else rec

