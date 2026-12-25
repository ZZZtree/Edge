import sys,copy,re,json
from pathlib import Path
sys.path.insert(0,'rc365')
from open_rig import *
from PIL import Image
out=Path('runs/20261220-skill48')
k=OpenStation(8);m=k.m;d0=copy.copy(k.d)
ix=np.arange(36,56);q=k.q[ix]
cam=mj.MjvCamera();cam.azimuth=155;cam.elevation=-10;cam.distance=.42;cam.lookat[:]=[-3.84,.021,1.364]
opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
renderer=mj.Renderer(m,height=384,width=384)

from scipy.optimize import least_squares
ix=ix[:8];q=q[:8]
def xyz(g):
 b=m.geom_bodyid[g]
 return k.d.xpos[b]+k.d.xmat[b].reshape(3,3)@m.geom_pos[g]
def fit(v):
 k.d.qpos[q]=v
 mj.mj_kinematics(m,k.d)
 return (xyz(996)-xyz(1008))*1000
lower,upper=m.actuator_ctrlrange[ix].T
def replay(v,label):
 k.d=d=copy.copy(d0)
 for n in range(240):
  k.target[ix]=v*min(1,(n+1)/140)
  k.step([0,0,.36,0])
 gap=mj.mj_geomDistance(m,d,996,1008,1,None)*1000
 renderer.update_scene(d,camera=cam,scene_option=opt)
 Image.fromarray(renderer.render()).save(out/f'{label}.png')
 print(label,'cmd',np.rad2deg(v).round(1),'angles',np.rad2deg(d.qpos[q]).round(1),'gap',gap,flush=True)
 return gap
def main():
 grid=[]
 for t in [0,30,60]:
  for i in [0,30,60]:
   for p in [0,45,80]:
    v=np.deg2rad([p,t,t,t,0,i,i,i])
    grid.append((np.linalg.norm(fit(v)),v))
 v=min(grid,key=lambda a:a[0])[1]
 replay(v,'grid')
 k.d=copy.copy(d0)
 def fn(x):
  r=fit(x)
  return np.r_[r-14*r/max(1e-6,np.linalg.norm(r)),x*.4]
 best=min([least_squares(fn,x,bounds=(lower,upper),max_nfev=100) for x in [v,(lower+upper)/2,np.deg2rad([30,30,45,30,8,40,40,30])]],key=lambda a:a.cost)
 replay(best.x,'ik')
finally_close=renderer.close
try:main()
finally:finally_close()
