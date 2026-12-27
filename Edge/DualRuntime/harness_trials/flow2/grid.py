from env7 import *
out=[]
for i in [8202,8203]:
 w=setup(i,2,span=10,rgb=True);rig=ColorRig(w);p=F/f'{i}ppo'
 d=json.load(open(p/'result.json'));arr=np.load(p/'replay.npz')['q']
 ims=[]
 for a in d['events']:
  if a['label'] in ('t0_lift','t0_present','t0_alone'):
   w.d.qpos[:]=arr[round(a['tick']/40)-1];mj.mj_forward(w.m,w.d)
   ims.append(rig.snap()[0][150:420,245:725])
 rig.rr.close()
 out.append(np.hstack(ims))
cv2.imwrite(os.environ['G']+'/grid.jpg',cv2.cvtColor(np.vstack(out),cv2.COLOR_RGB2BGR))
