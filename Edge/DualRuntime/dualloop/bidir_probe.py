"""Simulation-only, independent nodes from canonical starts. No post-action teleport in chains."""
from .actor_chain import *
from .actor_chain_view import recover
base=DATA/'bidir_v1'
tasks=[(0,(420,300)),(1,(540,300)),(0,(420,475)),(1,(540,475))]
def probe(s):
    cool()
    net=Actor(ROOT);w,specs=init(s);rig=ColorRig(w)
    rows=[];prior={}
    try:
        for phase in (0,1):
            if phase:
                for j,item in enumerate(items):
                    idx=w.m.jnt_qposadr[w.m.body_jntadr[w.m.body(item).id]]
                    w.d.qpos[idx:idx+2]=np.array(tasks[j][1])*.001
                    w.d.qpos[idx+3:idx+7]=[1,0,0,0]
                w.d.qvel[:]=0
                for _ in range(120):w.step()
            im=rig.snap()[0]
            for j,item in enumerate(items):
                i=phase*2+j
                view=detect(im,partial=True)[['orange','green'][j]]
                if phase and not view and j in prior:view=recover(im,prior[j],tasks[j][1])
                labels=[]
                if len(view)==1:
                    o=view[0];prior[j]=vars(o)
                    for a in net.generate(vars(o))[0]:
                        r=trial(w,o,a,item=item,dst=tasks[i][1])
                        labels.append('ok' if accepted(r) else 'contact' if r['ok'] else r['label'])
                        if accepted(r):break
                rows.append(labels or ['vision'])
    finally:rig.rr.close()
    (base/f'{s}_solo.json').write_text(json.dumps(rows))
    print(s,rows,flush=True)
if __name__=='__main__':
    base.mkdir(exist_ok=True)
    with ProcessPoolExecutor(7,mp_context=mp.get_context('spawn')) as pool:list(pool.map(probe,range(16100,16120)))
