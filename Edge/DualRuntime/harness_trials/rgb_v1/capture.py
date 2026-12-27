from dualloop.tidy import DATA,setup,mj,np,json
from dualloop.rgb_camera import ColorRig
from pathlib import Path
root=Path(__file__).parent
for seed in (9101,9102,9103):
 w=setup(seed,2,span=8,rgb=True,stations=(360,450,540,630))
 rig=ColorRig(w)
 try:
  for mode in ('normal','persistent'):
   q=np.load(DATA/'ten3'/f'{seed}-{mode}-1'/'replay.npz')['q']
   for i in range(24):
    w.d.qpos[:]=q[round((len(q)-1)*i/23)]
    mj.mj_forward(w.m,w.d)
    views=rig.snap()
    cams=[]
    for name in ('view2','wrist_cam_left','wrist_cam_right'):
     c=w.d.camera(name)
     cams.append([*c.xpos,*c.xmat,w.m.camera(name).fovy[0]])
    np.savez(root/f's_{seed}_{mode}_{i:02d}.npz',rgb=np.stack(views),cams=cams,truth=[w.pos(k) for k in w.items],names=list(w.items))
   print(seed,mode,flush=True)
 finally:rig.rr.close()
