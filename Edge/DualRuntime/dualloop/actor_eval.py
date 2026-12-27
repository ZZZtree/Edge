"""Shadow evaluation of both heads. Execute first verified candidate only, in MuJoCo."""
from .actor_sim import *
from .actor_policy import Actor
from .actor_checks import accepted
from .actor_shapes import world
from .engine import Engine,Order
from .dual_tasks import LeaseManager
import multiprocessing as mp
ROOT=DATA/'actor_net'

class Lane(Engine):
    def __init__(self,policy,o,fn):
        self.actor=policy;self.obs=o
        super().__init__(None,fn)
    def plan(self):
        while (c:=self.waiting.get()) is not None:
            try:
                c.check()
                c.plans,c.scores=self.actor.generate(vars(self.obs))
                c.emit('actor',plans=[asdict(a) for a in c.plans],scores=c.scores)
                c.check();self.ready.put(c)
            except Exception as exc:self.finish(c,str(exc))
        self.ready.put(None)

def evaluate(seed):
    cool()
    path=ROOT/f'eval_{seed}.json'
    if path.exists():return
    src=DATA/('actor_v1' if seed<14000 else 'actor_shapes')
    row=json.loads((src/f'{seed}.json').read_text())
    out=dict(seed=seed,actual=None,results=[])
    if not row['results']:
        out['status']='RGB unavailable'
    else:
        w,o=world(seed)
        assert abs(o.x-row['obs']['x'])<.01
        policy=Actor(ROOT)
        lease=LeaseManager()
        def execute(c):
            if not lease.acquire_all('actor',('left','shared'))[0]:raise ValueError('lease')
            try:
                out['scores']=c.scores
                original=w.d.qpos.copy()
                for i,a in enumerate(c.plans):
                    c.check();c.phase('preview')
                    r=trial(w,o,a,control=c)
                    assert np.array_equal(original,w.d.qpos)
                    out['results'].append(r)
                    if accepted(r):
                        out['selected']=i;break
                else:raise ValueError('unverified')
                c.check();c.phase('execute')
                out['actual'],frames=trial(w,o,a,control=c,live=True,save=True)
                np.savez_compressed(ROOT/f'{seed}.npz',q=frames)
                if not accepted(out['actual']):raise ValueError('execution failed')
                return dict(ok=True)
            finally:lease.release('actor',confirm=True)
        lane=Lane(policy,o,execute)
        try:
            status=lane.submit(Order(0,'pick',0,'actor',timeout=180)).result(185)['status']
            out.update(status=status,events=lane.events)
        finally:lane.close()
        out['calls']=len(out['results'])
        if len(out['results'])==1 and status=='done':
            fresh,obs=world(seed)
            other=policy.generate(vars(obs))[0][1]
            out['results'].append(trial(fresh,obs,other))
    path.write_text(json.dumps(out))
    print('LIVE',seed,out['status'],[v['label'] for v in out['results']],flush=True)
if __name__=='__main__':
    groups=json.loads((ROOT/'meta.json').read_text())['groups']
    with ProcessPoolExecutor(8,mp_context=mp.get_context('spawn')) as pool:
        list(pool.map(evaluate,groups['test']+groups['yaw']))
