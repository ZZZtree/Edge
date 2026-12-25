from hand import *
sys.path.insert(0,'rc365')
from open_rig import *
import copy
from PIL import Image
k=OpenStation(8);m=k.m;d0=copy.copy(k.d)
init=k.target.copy()

def episode(c,name,half,rot):
 k.d=d=copy.copy(d0);k.target=init.copy()
 bid=m.body(name).id
 def setobj(id,xyz,quat):
  q=d.joint(m.body(id).jntadr[0]);q.qpos[:]=[*xyz,*quat];q.qvel[:]=0
 setobj(m.body('piece3').id,[-2.425,0,.985],[1,0,0,0])
 setobj(bid,[-4,0,.905+half+.0003],[.70710678,0,0,.70710678] if rot else [1,0,0,0])
 mj.mj_forward(m,d)
 for _ in range(65):k.step([0,0,.36,0])
 z0=float(d.xpos[bid,2])
 def contacts():
  hits=set()
  for ct in d.contact:
   a,b=m.geom_bodyid[ct.geom]
   if m.body_rootid[b]==bid:a,b=b,a
   if m.body_rootid[a]==bid and m.body(b).name.startswith(('l_','r_')):hits.add(m.body(b).name[0])
  return sorted(hits)

 tag='dual';path=out/tag;path.mkdir(exist_ok=True)
 opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
 m.vis.quality.offsamples=0
 m.vis.global_.orthographic=1
 span=.55;m.vis.global_.fovy=span
 m.vis.map.znear=.001
 cams=[]
 for azi,elev in [(-54,-26),(-90,-90),(-90,0)]:
  cam=mj.MjvCamera();cam.azimuth=azi;cam.elevation=elev;cam.distance=1.;cam.lookat[:]=[-4,0,1.071];cam.orthographic=1
  cams.append(cam)
 with mj.Renderer(m,height=270,width=360) as rend:
  def observe(m,d,b,record):
   rec=[]
   for j,cam in enumerate(cams):
    rend.update_scene(d,camera=cam,scene_option=opt)
    rend.enable_segmentation_rendering()
    seg=rend.render();rend.disable_segmentation_rendering()
    valid=(seg[:,:,1]==mj.mjtObj.mjOBJ_GEOM)&(seg[:,:,0]>=0)
    obj=valid&(m.body_rootid[m.geom_bodyid[np.maximum(0,seg[:,:,0])]]==b)
    y,x=np.nonzero(obj)
    rec.append(None if len(x)<6 else [int(x.min()),int(y.min()),int(x.max()),int(y.max()),len(x)])
    Image.fromarray(rend.render()).save(path/f"{record['t']}_{j}.jpg",quality=85)
   record['boxes']=rec

  hist=[]
  def snap(t):
   r=dict(t=t,z=round(1000*(d.xpos[bid,2]-z0),2),fingers=contacts())
   observe(m,d,bid,r)
   h=r['boxes'][2];g=(hist or [r])[0]['boxes'][2]
   r['image_dz']=round((g[1]+g[3]-h[1]-h[3])*span*500/270,1) if h and g else None
   hist.append(r);print(t,r['z'],r['image_dz'],flush=True)
  snap(0)
  pose=np.array([0,.36]);clock=0
  for a,z,n in [(0,0,320),(20,0,355),(42,0,315),(42,0,100)]:
   for t in range(1,n+1):
    v=t/n;v=v*v*(3-2*v)
    val,h=pose*(1-v)+np.array([a,z])*v
    lo=min(41,int(val));k.target[k.arms]=k.path[lo]+(val-lo)*(k.path[lo+1]-k.path[lo])
    k.step([0,0,h,0]);clock+=5
    if t%60==0 or t==n:snap(clock)
   pose=np.array([a,z])
  (out/'dual.json').write_text(json.dumps(dict(tag=tag,history=hist)))
episode(0,'distr_counter_1_main',.101945,False)
