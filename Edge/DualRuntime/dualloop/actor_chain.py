"""Paired two-item four-transfer, single simulation world per run."""
from .actor_eval import *
from .actor_chain_motion import trial
from .actor_search import FIXED
from .actor_shapes import Dual,SubElement,ColorRig,detect
from graphlib import TopologicalSorter
out=DATA/'actor_chain'
items=['object','left_item']
def init(seed):
    rng=np.random.default_rng(seed)
    specs=[(rng.uniform(31,45),rng.uniform(92,133),rng.uniform(-10,10),x+rng.uniform(-15,15),rng.uniform(360,415)) for x in (420,540)]
    def edit(root):
        for j,name in enumerate(items):
            b=root.find("worldbody/body[@name='%s']"%name)
            for g in b.findall('geom'):b.remove(g)
            d,l,*_=specs[j]
            a=dict(type='cylinder',size=f'{d/2000} {l/2000}',quat='.70710678 .70710678 0 0') if (j+seed)%2 else dict(type='box',size=f'{d/2000} {l/2000} {d/2000}')
            SubElement(b,'geom',mass='.0105',rgba=['.95 .44 .08 1','.03 .68 .28 1'][j],**a)
    w=Dual(DATA,103,False,customize=edit)
    w.home[:]=model()[1]
    w.reset()
    for name,(d,l,yaw,x,y) in zip(items,specs):
        i=w.m.jnt_qposadr[w.m.body_jntadr[w.m.body(name).id]]
        t=np.deg2rad(yaw)/2
        w.d.qpos[i:i+7]=[x/1000,y/1000,-.235+d/2000,np.cos(t),0,0,np.sin(t)]
    w.d.qvel[:]=0
    for _ in range(200):w.step()
    return w,specs

def run(job):
    seed,mode=job;cool()
    w,specs=init(seed);rig=ColorRig(w)
    net=Actor(ROOT);lease=LeaseManager()
    results=[];done=set();graph={};last={}
    tasks=[(0,(420,300)),(1,(540,300)),(0,(420,475)),(1,(540,475))]
    for i,(j,dst) in enumerate(tasks):
        graph[i]=[last[j]] if j in last else [];last[j]=i
    start=time.monotonic()
    try:
        for i in TopologicalSorter(graph).static_order():
            j,dst=tasks[i];item=items[j]
            r=dict(i=i,item=item,dst=dst,labels=[],status='blocked')
            results.append(r)
            if not done.issuperset(graph[i]):continue
            im=rig.snap()[0]
            view=detect(im,partial=True)[['orange','green'][j]]
            if mode.endswith('_rgb') and i>=2 and len(view)==0:
                from .actor_chain_view import recover
                view=recover(im,results[i-2]['obs'],tasks[i-2][1])
                r['reacquired']=len(view)==1
            if len(view)!=1:r.update(status='vision');continue
            o=view[0];r['obs']=vars(o)
            if mode.startswith('actor'):plans=net.generate(vars(o))[0]
            else:plans=FIXED[1:3]
            assert lease.acquire_all(str(i),('left','shared'))[0]
            try:
                for a in plans:
                    before=w.d.qpos.copy()
                    b=trial(w,o,a,item=item,dst=dst)
                    assert np.array_equal(before,w.d.qpos)
                    r['labels'].append(b['label'] if not b['ok'] or accepted(b) else 'contact')
                    if not accepted(b):continue
                    z=trial(w,o,a,item=item,dst=dst,live=True)
                    r.update(status='done' if accepted(z) else 'execution',err=z.get('err'),a=asdict(a))
                    if accepted(z):done.add(i)
                    break
                else:r.update(status='preview')
            finally:lease.release(str(i),confirm=True)
            if r['status']=='execution':break
    finally:rig.rr.close()
    final=[float(np.linalg.norm(w.d.body(item).xpos[:2]*1000-tasks[2+j][1])) for j,item in enumerate(items)]
    row=dict(seed=seed,mode=mode,steps=results,specs=specs,final=final,complete=len(done)==4 and max(final)<=45,seconds=time.monotonic()-start)
    (out/f'{seed}_{mode}.json').write_text(json.dumps(row))
    print(seed,mode,[(x['status'],x['labels']) for x in results],flush=True)
if __name__=='__main__':
    out.mkdir(exist_ok=True)
    jobs=[(s,m+(sys.argv[3] if len(sys.argv)>3 else '')) for s in range(int(sys.argv[1]),int(sys.argv[2])) for m in (['actor','fixed'] if s%2 else ['fixed','actor'])]
    with ProcessPoolExecutor(6,mp_context=mp.get_context('spawn')) as pool:list(pool.map(run,jobs))
