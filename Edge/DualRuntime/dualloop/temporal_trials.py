"""Decision-level propagation of downstream storage footprints, MuJoCo only."""
from .bidir import *
from dataclasses import dataclass
from pathlib import Path
import copy
folder=DATA/'temporal_v1/test'
@dataclass(frozen=True)
class Node:
    item:int
    dst:tuple
    parents:tuple

def dag(seed,side):
    # A shares the staging region with the later B placement.
    rng=np.random.default_rng(seed+48000)
    x,y=map(int,[rng.integers(478,494),rng.integers(215,263)])
    gap=int(rng.integers(38,59)) if seed<17306 else [30,34,36,66,75,88][seed-17306]
    return (Node(0,(x,y),()),Node(1,(x+side*gap,y+int(rng.integers(-13,14)) if side else y+285),(0,)))

def decide(nodes,obs):
    parent=nodes[0];targets=[n.dst for n in nodes[1:] if 0 in n.parents]
    margin=.5*(obs[0].diameter+obs[1].diameter)+22
    def cost(k):
        x,y=parent.dst
        return sum(max(0.,margin-abs(x+30*k-u)) for u,v in targets if abs(y-v)<.5*(obs[0].length+obs[1].length)+20)+abs(k)*.01
    return sorted([0,-1,1],key=cost)

def clone(w):
    z=copy.copy(w);z.d=copy.copy(w.d);z.goal=w.goal.copy();z.cmd=w.cmd.copy()
    z.snapshots=[];z.tail=[];z.monitor=None;z.collision=None;z.events=[]
    return z
def frame(w,rig):
    rig.rr.update_scene(w.d,camera='view2')
    return rig.rr.render().copy()
def act(w,net,o,j,dst,aim):
    labels=[]
    for a in net.generate(vars(o))[0]:
        before=w.d.qpos.copy()
        b=trial(w,o,a,item=items[j],dst=dst,aim=aim)
        assert np.array_equal(before,w.d.qpos)
        labels.append('ok' if accepted(b) else 'contact' if b['ok'] else b['label'])
        if accepted(b):
            z=trial(w,o,a,item=items[j],dst=dst,aim=aim,live=True)
            assert accepted(z)
            return dict(ok=True,labels=labels,err=z['err'],action=asdict(a))
    return dict(ok=False,labels=labels)
def run(seed):
    cool();dest=folder/f'{seed}.json'
    if dest.exists():return
    w,specs=init(seed);rig=ColorRig(w);net=Actor(ROOT)
    try:
        d=detect(frame(w,rig),partial=True)
        good=all(len(d[k])==1 for k in ('orange','green'))
        row=dict(seed=seed,specs=specs,visible=good,plans={},first={},episodes=[])
        if good:
            obs=[d[k][0] for k in ('orange','green')]
            row["rgb"]=[vars(o) for o in obs]
            # Commit the entire priority order before observing any rollout outcome.
            for side in [-1,1,0]:
                nodes=dag(seed,side)
                row['plans'][side]=dict(nodes=[asdict(n) for n in nodes],order=decide(nodes,obs))
            states={}
            for k in [0,-1,1]:
                z=clone(w);dst=nodes[0].dst
                b=act(z,net,obs[0],0,dst,(dst[0]+30*k,dst[1]))
                row['first'][k]=b
                if b['ok']:states[k]=z
            for side in [-1,1,0]:
                plan=row['plans'][side];dst=plan['nodes'][1]['dst']
                cache={}
                for mode,order in [('center',[0]),('fixed_minus',[-1]),('fixed_plus',[1]),('back',plan['order'][:1]),('wrong',row['plans'][-side]['order'][:1])]:
                    k=order[0]
                    if k not in cache:
                        entry=dict(k=k,first=k in states,second=False,complete=False,reason='first')
                        if k in states:
                            z=clone(states[k])
                            v=detect(frame(z,rig),partial=True)['green']
                            if len(v)!=1:entry.update(reason='vision')
                            else:
                                b=act(z,net,v[0],1,dst,dst)
                                err=float(np.linalg.norm(z.d.body(items[0]).xpos[:2]*1000-nodes[0].dst))
                                entry.update(second=b['ok'],complete=b['ok'] and err<=45,orange_final=err,
                                    labels=b['labels'],reason=('ok' if err<=45 else 'displaced') if b['ok'] else 'second')
                        cache[k]=entry
                    row['episodes'].append(dict(side=side,mode=mode,**cache[k]))
        dest.write_text(json.dumps(row))
        print(seed,good,[(x['mode'],x['side'],x['reason']) for x in row['episodes'] if x['mode'] in ('center','back')],flush=True)
    finally:rig.rr.close()
if __name__=='__main__':
    folder.mkdir(exist_ok=True)
    with ProcessPoolExecutor(8,mp_context=mp.get_context('spawn')) as pool:list(pool.map(run,range(int(sys.argv[1]),int(sys.argv[2]))))
