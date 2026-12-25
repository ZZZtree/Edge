import json,sys,subprocess,functools
from pathlib import Path
from angle_rsi import AngleArm,sizes
import kitchen_video as kit
import numpy as np
import mujoco as mj
from PIL import Image,ImageDraw,ImageFont
d=Path(__file__).resolve().parent/'film'
def get(k):
 r=json.loads((d/f'film{k:02}.json').read_text(encoding='utf8'))
 return r
def choose(r,m='plan'):
 h=r[m]['hand']
 if not h:
  trial=r['runs'][r['intent']['hand']]['trials'][0]
  return {'frames':trial['frames'][:1],'reason':'invalid','sim':0},'拒绝执行',0
 z=r['runs'][h]
 if z.get('actual'):return z['actual'],'正式执行',len(z['trials'])
 j=max(range(len(z['trials'])),key=lambda j:z['trials'][j]['sim'])
 return z['trials'][j],'预演',j+1
def render(k):
 r=get(k)
 sizes[r['i']]=(r['w'],r['l'])
 b=AngleArm(r['i'])
 b.m.vis.global_.offwidth=960;b.m.vis.global_.offheight=540
 b.reset(dict(pose=r['pos']))
 rr=mj.Renderer(b.m,height=540,width=960)
 try:
  for mode in ['plan','intent']:
   if mode=='intent' and r['plan']['hand']==r['intent']['hand']:continue
   path=d/f'{k}_{mode}'
   path.mkdir(exist_ok=True)
   z,_,_=choose(r,mode)
   for j,(_,stage,q) in enumerate(z['frames']):
    dst=path/f'{j:03}.jpg'
    if dst.exists():continue
    b.d.qpos[:]=q;mj.mj_forward(b.m,b.d)
    cam=mj.MjvCamera();mj.mjv_defaultCamera(cam)
    cam.lookat[:]=[.546,-.42,-.131];cam.distance=.535;cam.azimuth=240;cam.elevation=-25
    rr.update_scene(b.d,camera=cam)
    sc=rr.scene
    for g in sc.geoms[:sc.ngeom]:
     if g.objid==3 and g.objtype==mj.mjtObj.mjOBJ_GEOM:g.rgba[:]=[.60,.49,.37,1]
    i=sc.ngeom;kit.decor(sc)
    for g in sc.geoms[i:sc.ngeom]:
     g.pos[1]=-.84-g.pos[1];g.pos[0]-=.11
    Image.fromarray(rr.render()).save(dst,quality=94,subsampling=0)
   print(k,mode,len(z['frames']),flush=True)
 finally:rr.close();b.close()
if __name__=='__main__' and sys.argv[1]=='render':
 from concurrent.futures import ProcessPoolExecutor
 with ProcessPoolExecutor(2) as pool:list(pool.map(render,map(int,sys.argv[2:])))
