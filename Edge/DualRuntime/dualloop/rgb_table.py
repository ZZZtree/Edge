"""Simulation adapter. Only RGB pixels and issued commands cross the policy boundary."""
from .tidy import setup,DATA,np,json,time,sys
from .rgb_camera import ColorRig
from .color_perception import detect,mask
from .rgb_actions import Player,prepare
from types import SimpleNamespace
from dataclasses import asdict
import cv2
from .rod import scene
def metrics(ims):
    a={}
    for k in ['blue','green','orange']:
        m=mask(ims[0],k)
        a[k]=[r.tolist() for r in cv2.connectedComponentsWithStats(m)[2][1:] if r[-1]>350]
    return a
def run(path,seed,span=25,mode='probe',**opts):
    path.mkdir()
    stations=opts.get('stations')
    w=setup(seed,2,span=span,rgb=True,stations=stations)
    rig=ColorRig(w)
    start=time.monotonic()
    record=dict(seed=seed,span=span,mode=mode,events=[],wall=0)
    audit=[]
    def snap(label):
        nonlocal rig
        if rig is None:rig=ColorRig(w)
        views=rig.snap()
        audit.append(dict(label=label,tick=w.ticks,truth={k:w.pos(k) for k in w.items},rgb=metrics(views)))
        if opts.get('display'):opts['display'](label,views,w.d.qpos.copy(),len(w.snapshots))
        if mode=='probe':np.savez_compressed(path/(label+'.npz'),*views)
        print(label,flush=True)
        return views
    def send(q):
        w.cmd[:]=q;w.step()
    try:
        initial_rgb=snap('initial')[0].copy()
        obs=detect(initial_rgb,columns=len(stations) if stations else 2)
        record['obs']={k:asdict(o) for k,o in obs.items()}
        # Fixed kinematics model, independent of the live world and its seed.
        calibration=scene()
        kin=SimpleNamespace(m=calibration.m,path=calibration.path,stations=stations or (435,575))
        player=Player(kin,w.home,send,opts.get('double',True))
        try:
            if mode=='probe':
                player.control=SimpleNamespace(check=lambda:None)
                for batch in [('p00','p01'),('p10','p11'),('t0',),('t1',)]:
                    paths=prepare(kin,batch,obs)
                    def watch(s):snap(batch[0]+'_'+s)
                    if len(batch)==2:player.pair(paths,watch)
                    else:player.transfer(batch[0],obs[batch[0]],paths[batch[0]],watch)
            else:
                from .rgb_scheduler import schedule
                rig.rr.close();rig=None
                def release():
                    nonlocal rig
                    if rig is not None:rig.rr.close();rig=None
                schedule(player,obs,snap,record,scope=mode,initial_rgb=initial_rgb,release=release,**opts)
        finally:
            if player.pool:player.pool.shutdown()
            record.update(chunks=player.chunks,wait=player.stall)
        before={k:w.pos(k) for k in w.items}
        for _ in range(300):w.step()
        record['scores']={}
        for k,goal in w.goals.items():
            if 'graph' in record and k not in record['graph']:continue
            p=w.pos(k);name='object' if k=='t0' else k
            pairs=[(w.geoms[i],w.geoms[j]) for i,j in w.d.contact.geom if name in (w.geoms[i],w.geoms[j])]
            dist=float(np.linalg.norm(np.subtract(p[:2],goal)))
            ok=dist<=45 and any('table' in a for a in pairs) and not any(b.startswith(('l_','r_')) for a in pairs for b in a) and np.linalg.norm(np.subtract(before[k],p))<3
            record['scores'][k]=[round(dist,2),bool(ok)]
    except Exception as exc:
        import traceback
        traceback.print_exc();record['error']=str(exc)
    finally:
        if rig is not None:rig.rr.close()
    record.update(stations=stations,events=audit,wall=round(time.monotonic()-start,3),sim=w.ticks*.001)
    print(seed,record.get('scores'),record.get('error'),record['wall'])
    np.savez_compressed(path/'replay.npz',q=np.array(w.snapshots+[w.d.qpos.copy()]))
    (path/'result.json').write_text(json.dumps(record))
    return record
if __name__=='__main__':
    for s in sys.argv[2:]:
        n,mode,d,p=s.split(',')
        run(DATA/(sys.argv[1]+s),int(n),mode=mode,double=int(d),prefetch=int(p))
