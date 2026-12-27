"""Two independent cleanup chains sharing two hands. Simulation only."""
from .rgb_table import run
from .tidy import DATA,setup,mj,np,json
from concurrent.futures import ProcessPoolExecutor
import sys,multiprocessing as mp,cv2
stations=(360,450,540,630)
def trial(args):
    root,seed,fault,dynamic=args
    cv2.setNumThreads(1)
    path=root/f'{seed}-{fault}-{dynamic}'
    r=run(path,seed,8,'full',fault=fault,dynamic=bool(dynamic),immediate=dynamic==2,stations=stations,two_chains=True)
    # Offline scoring for both interrupted and completed runs.
    w=setup(seed,2,span=8,rgb=True,stations=stations)
    q=np.load(path/'replay.npz')['q']
    def restore(i):
        w.d.qpos[:]=q[i];mj.mj_forward(w.m,w.d)
    restore(max(0,len(q)-10))
    prior={k:w.pos(k) for k in w.items}
    restore(-1)
    scores={}
    for k,g in w.goals.items():
        n='object' if k=='t0' else k
        contacts=[b if a==n else a for i,j in w.d.contact.geom for a,b in [(w.geoms[i],w.geoms[j])] if n in (a,b)]
        p=w.pos(k)
        scores[k]=bool('table' in contacts and not any(s.startswith(('l_','r_')) for s in contacts)
            and np.linalg.norm(np.subtract(p[:2],g))<=45 and np.linalg.norm(np.subtract(prior[k],p))<3)
    out=dict(seed=seed,fault=fault,dynamic=dynamic,items=sum(scores.values()),scores=scores,error=r.get('error'),wall=r['wall'],sim=r['sim'],order=[e.get('batch',e.get('event')) for e in r.get('reschedule',[])])
    (path/'audit.json').write_text(json.dumps(out))
    print('OUT',seed,fault,dynamic,out['items'],out['error'],out['order'],flush=True)
if __name__=='__main__':
    root=DATA/sys.argv[1];root.mkdir()
    specs=[(root,int(s),f,d) for s in sys.argv[2:] for f in ('occluded','normal','persistent') for d in ((0,1) if f=='normal' else (0,1,2))]
    with ProcessPoolExecutor(4,mp_context=mp.get_context('spawn')) as pool:list(pool.map(trial,specs))
