"""Simulation-only integration with the existing dualloop planning and execution lanes.
No physical adapter. Preview on isolated states, then re-execute the first feasible plan."""
from .fusion_sim import make,trial,ACTIONS,DATA,cv2,np,time,json,sys
from .engine import Engine,Order
from .fusion_features import Ranker
from .dual_tasks import LeaseManager
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace
import multiprocessing as mp
class CandidateLane(Engine):
    def __init__(self,backend,o,fn,policy):
        self.ranker=backend;self.obs=o;self.choice=policy
        super().__init__(None,fn)
    def plan(self):
        while (c:=self.waiting.get()) is not None:
            try:
                c.check()
                start=time.perf_counter_ns()
                if self.choice=='fusion':
                    c.actions,score,_=self.ranker.predict(vars(self.obs),ACTIONS)
                elif self.choice=='rule':c.actions=list(range(len(ACTIONS)))
                elif self.choice=='frequency':
                    c.actions=np.argsort(-self.ranker.bank['y'].mean(0),kind='stable').tolist()
                else:raise ValueError('policy')
                c.emit('candidate_order',order=c.actions,cost_us=int((time.perf_counter_ns()-start)/1000))
                c.check();self.ready.put(c)
            except Exception as e:self.finish(c,str(e))
        self.ready.put(None)

def run(args):
    path,seed,policy,budget=args
    cv2.setNumThreads(1)
    backend=Ranker(path)
    w,o=make(seed)
    record=dict(seed=seed,policy=policy,previews=[],obs=vars(o),ok=False)
    lease=LeaseManager()
    def motion(c):
        if not lease.acquire_all('fusion',('left','shared'))[0]:raise ValueError('busy')
        try:
            initial=w.d.qpos.copy()
            for idx in c.actions[:budget]:
                c.check();c.phase('preview')
                result=trial(w,o,ACTIONS[idx],control=c)
                assert np.array_equal(w.d.qpos,initial)
                record['previews'].append(dict(result,action=idx))
                if not result['ok']:continue
                c.check();c.phase('execute')
                outcome,frames=trial(w,o,ACTIONS[idx],save=True,live=True,control=c)
                record.update(actual=outcome,ok=bool(outcome['ok']),chosen=idx)
                np.savez_compressed(path/f'{seed}_{policy}.npz',q=frames)
                if not outcome['ok']:raise ValueError('live verification failed')
                return dict(ok=True)
            raise ValueError('no feasible plan within budget')
        finally:lease.release('fusion',confirm=True)
    lane=CandidateLane(backend,o,motion,policy)
    try:
        res=lane.submit(Order(0,'pick_and_place',0,'fusion',timeout=180)).result(timeout=190)
        record['status']=res['status']
    finally:
        lane.close();record['events']=lane.events
    (path/f'{seed}_{policy}.json').write_text(json.dumps(record))
    print('RESULT',seed,policy,record['status'],len(record['previews']),record.get('chosen'),flush=True)
if __name__=='__main__':
    path=DATA/sys.argv[1]
    seeds=json.loads((path/'summary.json').read_text())['splits']['test'][:int(sys.argv[2])]
    with ProcessPoolExecutor(5,mp_context=mp.get_context('spawn')) as pool:
        list(pool.map(run,[(path,s,m,3) for s in seeds for m in ['rule','frequency','fusion']]))
