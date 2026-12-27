from dualloop.tidy import setup,mj,np
from dualloop.rgb_camera import ColorRig
from pathlib import Path
root=Path(__file__).parent
w=setup(9311,2,span=8,rgb=True,stations=(360,450,540,630))
rig=ColorRig(w)
try:
 rng=np.random.default_rng(12671)
 palette=[[.12,.45,.81],[.12,.75,.32],[.95,.44,.08]]
 for i,side in enumerate([0]+list(rng.permutation([0,1,2]*6))):
  target='p'+str(rng.integers(4))+str(side)
  for k,(x,y,l,r) in w.items.items():
   name='object' if k=='t0' else k
   b=w.m.body(name)
   idx=w.m.jnt_qposadr[w.m.body_jntadr[b.id]]
   w.d.qpos[idx:idx+2]=(np.array([x,y])+rng.uniform(-12,12,2))*.001
   w.m.geom_rgba[b.geomadr[0],:3]=palette[2 if k==target else rng.integers(2)]
  mj.mj_forward(w.m,w.d)
  cams=[]
  for name in ('view2','wrist_cam_left','wrist_cam_right'):
   c=w.d.camera(name);cams.append([*c.xpos,*c.xmat,w.m.camera(name).fovy[0]])
  np.savez(root/f'case{i:02d}.npz',rgb=np.stack(rig.snap()),cams=cams,truth=w.pos(target) if target in w.items else [])
finally:rig.rr.close()
