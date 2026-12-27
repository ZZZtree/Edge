"""Seeded additional fixtures. Observation is extracted from RGB alone."""
from .actor_sim import *
from .dual_offset import Dual
from .rgb_camera import ColorRig
from .color_perception import detect
from xml.etree.ElementTree import SubElement

def extra(seed):
    rng=np.random.default_rng(seed)
    l=float(rng.uniform(93,133))
    d=float(rng.uniform(30,42))
    flat=seed<14100
    angle=float(rng.uniform(-5,5)) if flat else float(rng.choice([-1,1])*rng.uniform(6,12))
    def modify(root):
        b=root.find("worldbody/body[@name='object']")
        for g in b.findall('geom'):b.remove(g)
        params=dict(type='box',size=f'{d/2000} {l/2000} {d/2000}') if flat else dict(type='cylinder',size=f'{d/2000} {l/2000}',quat='.70710678 .70710678 0 0')
        SubElement(b,'geom',mass='.0105',rgba='.95 .44 .08 1',**params)
    w=Dual(DATA,103,True,customize=modify)
    w.ends[1]=w.ends[0]
    w.pose[2]=-.235+d/2000
    w.home[:]=model()[1]
    w.reset((float(rng.uniform(-38,82)),float(rng.uniform(351,422))))
    # Dual.reset sets identity. Apply yaw to the free body once at initialisation.
    addr=w.m.jnt_qposadr[w.m.body_jntadr[w.body[0]]]
    w.d.qpos[addr+3:addr+7]=[np.cos(np.deg2rad(angle/2)),0,0,np.sin(np.deg2rad(angle/2))]
    mj.mj_forward(w.m,w.d)
    for _ in range(100):w.step()
    w.ticks=0;w.snapshots=[]
    rig=ColorRig(w)
    try:im=rig.snap()[0]
    finally:rig.rr.close()
    obs=detect(im,partial=True)['orange']
    if len(obs)!=1:raise ValueError('no unique RGB candidate')
    return w,obs[0]

def world(s):
    return make(s) if s<14000 else extra(s)

def sample(s):
    from .actor_search import FIXED,prior
    cool()
    base=DATA/'actor_shapes';dest=base/f'{s}.json'
    if dest.exists():return
    try:w,o=extra(s)
    except ValueError as e:
        dest.write_text(json.dumps(dict(seed=s,error=str(e),results=[])))
        print(s,e,flush=True);return
    rng=np.random.default_rng(s+424)
    plans=FIXED+[Action()]
    if s<14016:
        for p in (0,1):
            mu=prior(vars(o),p)
            for _ in range(2):
                plans.append(bounded(p,rng.normal(mu,[4,5,1.6,2.5,6,.04,.04])))
    rows=[trial(w,o,a) for a in plans]
    dest.write_text(json.dumps(dict(seed=s,obs=vars(o),results=rows)))
    print(s,[r['ok'] for r in rows],flush=True)
if __name__=='__main__':
    (DATA/'actor_shapes').mkdir(exist_ok=True)
    with ProcessPoolExecutor(8) as pool:list(pool.map(sample,list(range(14000,14028))+list(range(14100,14108))))
