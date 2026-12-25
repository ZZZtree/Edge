from pathlib import Path
import sys,json,os,time
import numpy as np
sys.path.insert(0,str(Path.home()/'MotionRuntime/grasp13'))
import sim
from frozen_camera import Camera
from robots.marvin import adapter
from motion.execute import verified
out=Path(__file__).parent/'results'/'frozen'
items=[1,4,3,13,0,5,6,14,16,17,20,21]
def generate(done=()):
 old={r['idx']:r for r in sim.rows('runs')}
 for i in items:
  c,models=sim.shapes(i)
  camera=Camera(models[0])
  try:
   for g in (0,3,2,5):
    if 6*i+g in done:continue
    rng=np.random.default_rng(57100+6*i+g)
    pose=(g,g<3,int(rng.integers(-55,56)),*rng.integers(-21,22,2).tolist())
    hands=[sim.prepare(i,c,m,pose) for m in models]
    xyz,bb,dt=camera.read(hands[0],None)
    if bb[2] and np.linalg.norm(xyz[:2]-bb[2])<=3:
     xyz[:2]=(xyz[:2]+np.array(bb[2]))/2
    height=float(np.mean([a[1] for a in camera.dims[:2]]))
    v=dict(xyz=xyz.tolist(),height=height)
    branches={}
    for j,k in enumerate('BA'):
     skill=['pinch','side_grasp'][j]
     for dx in [0,5,-5]:
      goal,cmd=sim.target(v,bool(j),dx)
      assert tuple(cmd)==adapter.POSES[skill]
      pre=sim.run(hands[j],bool(j),goal,cmd,preview=True)
      full=sim.run(hands[j],bool(j),goal,cmd) if pre['pass0'] or dx==0 else None
      branches[k+str(dx)]=dict(pre=pre,full=full,strict=verified(full))
      if pre['pass0']:break
    yield dict(idx=i*6+g,i=i,g=g,name=old[i*6+g]['name'],pose=pose,v=v,bb=bb,dims=camera.dims,
      err=float(np.linalg.norm(xyz-hands[0].d.xpos[hands[0].b]*1000)),ms=dt,branches=branches)
  finally:camera.close()
if __name__=='__main__':
 done={r['idx'] for r in map(json.loads,(out/'paired.jsonl').read_text().splitlines())} if (out/'paired.jsonl').exists() else set()
 with (out/'paired.jsonl').open('a') as f:
  for n,r in enumerate(generate(done),len(done)):
   print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
   print(n,r['idx'],round(r['err'],2),[k for k,v in r['branches'].items() if v['strict']],flush=True)
   if n==7:assert max(x['err'] for x in map(json.loads,(out/'paired.jsonl').read_text().splitlines()))<10

