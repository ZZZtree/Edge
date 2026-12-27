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
    flat=seed%3==0
    angle=float(rng.choice([-1,1])*rng.uniform(12,30))
    def modify(root):
        b=root.find("worldbody/body[@name='object']")
        for g in b.findall('geom'):b.remove(g)
        params=dict(type='box',size=f'{d/2000} {l/2000} {d/2000}') if flat else dict(type='cylinder',size=f'{d/2000} {l/2000}',quat='.70710678 .70710678 0 0')
        if seed%3==2:params.update(type='capsule',size=f'{d/2000} {(l-d)/2000}')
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

from .actor_policy import Actor
from .actor_checks import accepted
from .actor_search import FIXED
import multiprocessing as mp
def test(s):
    cool()
    result=dict(seed=s,kind=['box','rod','capsule'][s%3])
    try:w,o=extra(s)
    except ValueError as exc:result.update(error=str(exc))
    else:
        net=Actor(DATA/'actor_net')
        result['obs']=vars(o)
        for mode,plans in [('fixed',FIXED[1:3]),('actor',net.generate(vars(o))[0])]:
            result[mode]=[]
            for a in plans:
                b=trial(w,o,a)
                result[mode].append(b['label'] if not b['ok'] or accepted(b) else 'contact')
                if accepted(b):break
    print(result,flush=True)
    return result
if __name__=='__main__':
    with ProcessPoolExecutor(4,mp_context=mp.get_context('spawn')) as pool:
        rows=list(pool.map(test,range(18000,18024)))
    (DATA/'actor_chain'/'ood.json').write_text(json.dumps(rows))
