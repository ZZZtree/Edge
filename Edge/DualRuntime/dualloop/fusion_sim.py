"""RGB proposal generation and MuJoCo labels. Fixed transfer destination."""
import copy,time,json,sys,cv2
from types import SimpleNamespace
from .rod import scene,np,mj
from .rod_trial import build,mirror
from .rgb_actions import Player
from .rgb_camera import ColorRig
from .color_perception import detect
from .dual_offset import DATA
from functools import lru_cache
ACTIONS=[(0,0,0,0),(0,0,5,0),(0,0,-5,0),(-7,0,2,0),(7,0,2,0),(0,9,0,0),(0,-9,0,0),(0,0,8,6)]
@lru_cache(None)
def model():
    w=scene()
    home=w.home.copy()
    home[:,7:]=w.path[:,1570,7:]
    home[0,:7]=build(w,435,550,0,200)[20]
    home[1,:7]=mirror(home[0,:7])
    return w,home,build(w,435,545,0)

def make(seed):
    rng=np.random.default_rng(seed)
    l=float(rng.uniform(78,148));d=float(rng.uniform(32,60))
    w=scene(l,d/2)
    w.home[:]=model()[1]
    w.reset((float(rng.uniform(-55,100)),float(rng.uniform(341,429))))
    rig=ColorRig(w)
    try:views=rig.snap()
    finally:rig.rr.close()
    obs=detect(views[0],partial=True)['orange']
    if len(obs)!=1:raise ValueError('count '+str(len(obs)))
    return w,obs[0]

def trial(w,o,action,save=False,live=False,control=None):
    t=time.monotonic()
    kin,home,end=model()
    z=copy.copy(w);z.d=copy.copy(w.d);z.goal=w.goal.copy();z.cmd=w.cmd.copy()
    z.snapshots=[];z.tail=[];z.monitor=None;z.collision=None
    if live:z=w
    dx,dy,dz,roll=action
    def send(q):
        z.cmd[:]=q;z.step()
    p=Player(kin,home,send,False)
    p.control=control or SimpleNamespace(check=lambda:None)
    res=dict(ok=0,label='ik')
    def check(stage):
        if live:return  # No truth-dependent gate on execution. Only score after release.
        zpos=z.d.body('object').xpos[2]*1000
        if stage in ('lift','carry') and zpos< -165:
            res['label']='empty' if stage=='lift' else 'slip'
            raise ValueError(res['label'])
    try:
        a=build(kin,o.x+dx,o.y+dy,roll,160)
        if dz:
            a=np.array([a[i]+(a[i+1]-a[i])*dz/10 for i in range(16)]) if dz>0 else np.array([a[i]+(a[i]-a[max(i-1,0) if i else 1])*dz/10 if i else a[0]+(a[1]-a[0])*dz/10 for i in range(16)])
        p.pair({'obj':(0,a,end,0)},check)
        pos=z.d.body('object').xpos*1000
        err=float(np.linalg.norm(pos[:2]-[435,545]))
        contacts=[b if a=='object' else a for i,j in z.d.contact.geom for a,b in [(z.geoms[i],z.geoms[j])] if 'object' in (a,b)]
        ok=err<=45 and 'table' in contacts and not any(n.startswith(('l_','r_')) for n in contacts) and np.linalg.norm(z.d.qpos[-7:-4]-z.snapshots[-6][-7:-4])<.003
        res.update(ok=int(ok),label='ok' if ok else 'place',err=err)
    except (ValueError,RuntimeError) as e:
        if z.collision:res['label']='collision'
        res['error']=str(e)
    res['ms']=round((time.monotonic()-t)*1000,2)
    if save:return res,np.array(z.snapshots)
    return res

def collect(args):
    base,seed=args
    cv2.setNumThreads(1)
    from pathlib import Path
    while int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())>69000:time.sleep(10)
    f=base/f'{seed}.json'
    if f.exists():return
    try:
        w,o=make(seed)
        r=dict(seed=seed,obs=vars(o),actions=ACTIONS,results=[trial(w,o,a) for a in ACTIONS])
        print(seed,round(o.diameter,1),[b['label'] for b in r['results']],int(sum(b['ms'] for b in r['results'])),flush=True)
    except Exception as e:
        (base/f'{seed}.failure').write_text(repr(e));print('ERROR',seed,e,flush=True);return
    f.with_suffix('.tmp').write_text(json.dumps(r));f.with_suffix('.tmp').rename(f)

if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    base=DATA/sys.argv[1];base.mkdir(exist_ok=True)
    with ProcessPoolExecutor(int(sys.argv[4])) as p:list(p.map(collect,[(base,i) for i in range(int(sys.argv[2]),int(sys.argv[3]))]))
