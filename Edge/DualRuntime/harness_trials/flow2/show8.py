from env7 import *
from dualloop.color_perception import mask
G=Path(os.environ['G'])
out=[]
for case in ('8203ppo','8203m6','8201m6','8503m6'):
 w=setup(int(case[:4]),2,span=10,rgb=True);rig=ColorRig(w)
 path=(F if case.endswith('ppo') else G)/case
 r=json.load(open(path/'result.json'));frames=np.load(path/'replay.npz')['q'];imgs=[]
 if case.startswith('8203'):
  for label in ('t0_present','t0_alone','t0_done'):
   a=next(e for e in r['events'] if e['label']==label)
   w.d.qpos[:]=frames[round(a['tick']/40)-1];mj.mj_forward(w.m,w.d)
   imgs.append(rig.snap()[0][150:440,230:710])
  out.append(np.hstack(imgs))
 else:
  for t in (0,-1):
   w.d.qpos[:]=frames[t];mj.mj_forward(w.m,w.d)
   views=rig.snap();imgs.append(np.hstack([cv2.resize(im,(480,300))for im in views]))
   print(case,t,[[(int(x),int(y),int(b),int(h))for x,y,b,h,n in cv2.connectedComponentsWithStats(mask(im,'orange'))[2][1:] if n>1300] for im in views])
  cv2.imwrite(str(G/(case+'.jpg')),cv2.cvtColor(np.vstack(imgs),cv2.COLOR_RGB2BGR))
 rig.rr.close()
cv2.imwrite(str(G/'motion.jpg'),cv2.cvtColor(np.vstack(out),cv2.COLOR_RGB2BGR))
