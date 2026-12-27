from dualloop.tidy import setup,mj,np,json
from pathlib import Path
root=Path(__file__).parent
w=setup(9127,2,span=8,rgb=True,stations=(360,450,540,630))
for seed in (9127,9128,9129):
 pair=[]
 for fast in (0,1):
  p=root/f'run{seed}_{fast}'
  r=json.loads((p/'result.json').read_text())
  q=np.load(p/'replay.npz')['q']
  pair.append(q)
  def restore(i):
   w.d.qpos[:]=q[i];mj.mj_forward(w.m,w.d)
  restore(-10)
  prior={k:w.pos(k) for k in w.items}
  restore(-1)
  scores={}
  for k,g in w.goals.items():
   n='object' if k=='t0' else k
   contacts=[b if a==n else a for i,j in w.d.contact.geom for a,b in [(w.geoms[i],w.geoms[j])] if n in (a,b)]
   pos=w.pos(k)
   scores[k]=bool('table' in contacts and not any(s.startswith(('l_','r_')) for s in contacts)
        and np.linalg.norm(np.subtract(pos[:2],g))<=45 and np.linalg.norm(np.subtract(prior[k],pos))<3)
  print(seed,fast,sum(scores.values()),r.get('error'),q.shape,flush=True)
 print('identical',np.array_equal(*pair))
