"""New benchmark, no changes to adaptive hand or its acceptance checks."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from adaptive_hand import Arm,run_case,sizes,OUT
from concurrent.futures import ProcessPoolExecutor
import numpy as np,json,time
dest=OUT/'generalize'
dest.mkdir(exist_ok=True)
novel={41:(18,82),42:(23,91),43:(32,96),44:(40,110),45:(55,125)}
def run(group):
 i,phase=group
 sizes.update(novel)
 b=Arm(i)
 path=dest/f'{phase}_{i}.jsonl'
 try:
  b.reset(dict(pose=[6,True,0,0,0]));b.observe(b.d)
  with path.open('w') as f:
   for n,center in enumerate([-72,-32,-17,-2,12,27,39,76,None,None]):
    seed=178200+10000*['learn','gate','known','novel'].index(phase)+100*i+n
    rng=np.random.default_rng(seed)
    yaw=int(rng.integers(-80,81)) if center is None else center+int(rng.integers(-5,6))
    pos=[n,center is None,yaw,*rng.integers(-55,56,2).tolist()]
    def get(k):
     t=time.perf_counter()
     v=run_case(b,pos,seed,k)
     v['cost']=(time.perf_counter()-t)*1000
     return v
    options={0:get(0)}
    obs=options[0].get('sensor')
    if obs and obs['flat'] and center is not None:
     if abs(obs['yaw'])<=45: options[2]=get(2)
     options[1]=get(1)
    print(json.dumps(dict(phase=phase,i=i,dim=sizes[i],seed=seed,pose=pos,options=options)),file=f,flush=True)
 finally:b.close()
 print('done',group,flush=True)
if __name__=='__main__':
 with ProcessPoolExecutor(4) as pool:
  list(pool.map(run,[(i,phase) for phase in ('learn','gate','known','novel') for i in (novel if phase=='novel' else [1,21,3,20,16])]))
