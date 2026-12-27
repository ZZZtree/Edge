from dualloop.tidy import setup,mj,np
from dualloop.rgb_camera import ColorRig
from pathlib import Path
root=Path(__file__).parent
w=setup(9311,2,span=8,rgb=True,stations=(360,450,540,630))
rig=ColorRig(w)
try:
 for seed in range(9500,9560):
  rng=np.random.default_rng(seed)
  for k,(x,y,l,r) in w.items.items():
   name='object' if k=='t0' else k
   idx=w.m.jnt_qposadr[w.m.body_jntadr[w.m.body(name).id]]
   w.d.qpos[idx:idx+2]=(np.array([x,y])+rng.uniform(-16,16,2))*.001
  mj.mj_forward(w.m,w.d)
  cams=[]
  for name in ('view2','wrist_cam_left','wrist_cam_right'):
   c=w.d.camera(name)
   cams.append([*c.xpos,*c.xmat,w.m.camera(name).fovy[0]])
  np.savez(root/f'hold_{seed}.npz',rgb=np.stack(rig.snap()),cams=cams,truth=[w.pos(k) for k in w.items],names=list(w.items))
finally:rig.rr.close()
