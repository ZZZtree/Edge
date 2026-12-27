"""Policy in the loop: no access to precomputed evaluation trials."""
from .temporal_trials import dag
from .future_zone import init,ColorRig,detect,frame,act,items,Actor,ROOT,cool,asdict,ProcessPoolExecutor,mp
from .temporal_model import *
def episode(job):
    s,side=job
    cool()
    net=Actor(ROOT);p=Policy();nodes=[asdict(n) for n in dag(s,side)]
    w,_=init(s);rig=ColorRig(w)
    log=dict(seed=s,side=side,complete=False,trace=[])
    try:
        d=detect(frame(w,rig),partial=True)
        if all(len(d[h])==1 for h in ('orange','green')):
            obs=[d[h][0] for h in ('orange','green')]
            dst=nodes[0]['dst'];history=[]
            for i in range(3):
                k,score=p.select([vars(o) for o in obs],nodes,history)
                b=act(w,net,obs[0],0,dst,(dst[0]+30*k,dst[1]))
                log['trace'].append(dict(k=k,scores=score,first=b))
                if not b['ok']:
                    history.append((k,b['labels'][-1]))
                    continue
                next_obs=detect(frame(w,rig),partial=True)['green']
                if len(next_obs)==1:
                    target=nodes[1]['dst']
                    z=act(w,net,next_obs[0],1,target,target)
                    log['second']=z
                    err=float(np.linalg.norm(w.d.body(items[0]).xpos[:2]*1000-dst))
                    log.update(err=err,complete=z['ok'] and err<=45)
                break
    finally:rig.rr.close()
    (base/f'live_{s}_{side}.json').write_text(json.dumps(log))
    print(s,side,log['complete'],flush=True)
if __name__=='__main__':
    with ProcessPoolExecutor(3,mp_context=mp.get_context('spawn')) as pool:list(pool.map(episode,[(s,j) for s in [17300,17306,17311] for j in [-1,1]]))
