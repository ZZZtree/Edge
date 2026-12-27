"""Bounded skill search for the simulation arm. Offsets in mm, roll/approach in degrees."""
from .fusion_sim import model,make,DATA,np,mj,cv2,copy,SimpleNamespace,json,time,sys,Player
from .rod_trial import fit,target
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass,asdict

@dataclass(frozen=True)
class Action:
    pinch:int=0
    dx:float=0
    dy:float=0
    dz:float=-5
    roll:float=0
    lean:float=0
    thumb:float=0
    curl:float=0

LOW=np.array([-12,-14,-10,-14,-14,-.06,-.04])
HIGH=np.array([12,14,4,14,14,.16,.17])
def vector(a):return np.array(list(asdict(a).values())[1:])
def bounded(p,x):return Action(int(p),*map(float,np.round(np.clip(x,LOW,HIGH),3)))

def path(kin,o,a):
    q=np.array([-.87,-1.55,1.22,-1.79,.27,.01,.57])
    rows=[]
    for z in range(0,151,10):
        x=o.x+a.dx+np.tan(np.deg2rad(a.lean))*z
        err,q=fit(kin,target(kin,1570,x,o.y+a.dy,-210.55+a.dz+z,a.roll),q)
        if err>.45:raise ValueError('IK')
        rows.append(q)
    return np.asarray(rows)

def hand(kin,a):
    # Explicitly close thumb/index only in pinch mode; other fingers stay at pregrasp.
    cmd=kin.path.copy()
    closing=cmd[0,1570:2170]
    scale=np.linspace(0,1,len(closing))[:,None]
    closing[:,8:11]+=scale*a.thumb
    for start in [12,16,20,24]:
        if a.pinch and start>12:closing[:,start:start+3]=closing[0,start:start+3]
        else:closing[:,start:start+3]+=scale*a.curl
    return SimpleNamespace(path=cmd)

def trial(w,o,a,live=False,control=None,save=False,double=False):
    start=time.monotonic()
    kin,home,end=model()
    if not np.all(np.isfinite(vector(a))) or np.any(vector(a)<LOW) or np.any(vector(a)>HIGH) or a.pinch not in (0,1):raise ValueError('outside action bounds')
    if live:z=w
    else:
        z=copy.copy(w);z.d=copy.copy(w.d);z.goal=w.goal.copy();z.cmd=w.cmd.copy()
        z.snapshots=[];z.tail=[];z.monitor=None;z.collision=None
    def send(q):
        z.cmd[:]=q;z.step()
    p=Player(hand(kin,a),home,send,double)
    p.control=control or SimpleNamespace(check=lambda:None)
    res=dict(a=asdict(a),ok=0,label='ik',reward=-2.)
    def check(stage):
        if stage in ('lift','carry'):
            pos=z.d.body('object').xpos*1000
            res[stage]=pos.tolist()
            links=set()
            for i,j in z.d.contact.geom:
                x,y=z.geoms[i],z.geoms[j]
                if 'object' in (x,y):links.add(y if x=='object' else x)
            res[stage+'_links']=sorted(links)
            if pos[2]<-165 and not live:
                res.update(label='empty' if stage=='lift' else 'slip',reward=0. if stage=='lift' else .25)
                raise ValueError(res['label'])
    try:
        pick=path(kin,o,a)
        p.pair({'obj':(0,pick,end,0)},check)
        pos=z.d.body('object').xpos*1000
        res['end']=pos.tolist()
        err=float(np.linalg.norm(pos[:2]-[435,545]))
        contacts=[b if g=='object' else g for i,j in z.d.contact.geom for g,b in [(z.geoms[i],z.geoms[j])] if 'object' in (g,b)]
        ok=err<=45 and 'table' in contacts and not any(n.startswith(('l_','r_')) for n in contacts) and np.linalg.norm(z.d.qpos[-7:-4]-z.snapshots[-6][-7:-4])<.003 and min(res['lift'][2],res['carry'][2])>=-165
        res.update(ok=int(ok),label='ok' if ok else 'place',err=err,reward=float((2 if ok else .5)+np.exp(-err/45)))
    except (ValueError,RuntimeError) as exc:
        if z.collision:res.update(label='collision',reward=-1.)
        res['error']=str(exc)
    finally:
        if p.pool:p.pool.shutdown()
    res.update(chunks=p.chunks,wait_ms=p.stall*1000)
    res['ms']=round((time.monotonic()-start)*1000,2)
    if save:return res,np.array(z.snapshots)
    return res

def scenes():
    for f in sorted((DATA/'fusion_v1').glob('[0-9]*.json')):
        r=json.loads(f.read_text())
        if not any(b['ok'] for b in r['results']):yield r

def cool():
    cv2.setNumThreads(1)
    while int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())>68000:time.sleep(12)

def pilot(job):
    base,r=job;cool()
    w,o=make(r['seed'])
    assert abs(o.x-r['obs']['x'])<.01
    actions=[Action(p,dx,dy,z,roll,lean,t,c) for p in [0,1] for dx,dy,z,roll,lean,t,c in [
        (0,0,-5,0,0,.04,.04),(0,-5,-5,0,0,.08,.09),(0,0,-6,4,5,.015,.08),
        (0,0,-6,-4,-5,.07,.025),(0,0,-7,0,0,0,0),(0,0,-4,0,0,.10,.12)]]
    out=[]
    for i,a in enumerate(actions):
        result=trial(w,o,a);out.append(result)
        print(r['seed'],i,result['label'],round(result.get('err',0)),flush=True)
    (base/f"{r['seed']}.json").write_text(json.dumps(dict(obs=vars(o),results=out)))
if __name__=='__main__':
    base=DATA/'actor_pilot';base.mkdir(exist_ok=True)
    rows=list(scenes());print(len(rows))
    train=[r for r in rows if r['seed']<13140]
    ids=sorted(train,key=lambda r:r['obs']['diameter'])[::6]
    with ProcessPoolExecutor(8) as pool:list(pool.map(pilot,[(base,r) for r in ids]))
