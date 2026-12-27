"""Simulate common trajectories. Replay policies stop at first veto."""
from .sight_probe import Rig
from .sight_gate import VisualGate
from .rod_handoff import ready,travel,slide,fingers,info,grip,DATA,np,sys,json,time
def run(folder,length,fault,live=False,radius=24.5,progress=None,x_mm=435,reach_mm=60,place=False,correct=False):
    policy=['open','visual','physical','strict','stationary'][int(live)]
    w=ready(length,radius,x_mm,reach_mm)
    rig=Rig(w)
    gate=VisualGate(policy in ('strict','stationary'),policy=='stationary')
    row=dict(correct=correct,x_mm=x_mm,reach_mm=reach_mm,place=place,policy=policy,length=length,radius=radius,fault=fault,live=live,events=[],release=False)
    src,dst,x,y,reach=w.transfer
    class Stop(Exception):pass
    def sample(stage):
        t=time.monotonic()
        views=rig.snap()
        blocked=stage in ['grip','probe','back'] and fault in ['black','head','wrist']
        if blocked:
            for im,depth in (views[1:] if fault=='wrist' else views[:1 if fault=='head' else 3]):im.fill(0);depth.fill(0)
        s=time.monotonic()
        decision=gate.observe(stage,views)
        if correct and stage in ('placed','settled'):
            from .long_vision import tabletop
            uv=tabletop(views[0],x)
            gate.hist[stage]['landing']=uv
            last=gate.hist.get('placed',{}).get('landing')
            decision='UNKNOWN' if uv is None or last is None else ('TRACKED' if np.linalg.norm(np.subtract(uv,[x,-60]))<=30 and np.linalg.norm(np.subtract(uv,last))<5 else 'UNVERIFIED')
        allowed=decision not in ('UNKNOWN','LOST','UNVERIFIED')
        now=time.monotonic()
        pos,h,c=info(w)
        # Evaluation channel: never supplied to VisualGate.
        source=grip(w,0)
        receiver=grip(w,1)
        contact=True if stage=='table' else h>45 and (source and receiver if stage=='back' else receiver if stage in ('alone','precarry','carry') else source)
        row['events'].append(dict(stage=stage,tick=w.ticks,state=decision,visual=allowed,contact=bool(contact),xyz=pos,h=h,fingers=c,obs=gate.hist[stage],render_ms=round(1000*(s-t),2),vision_ms=round(1000*(now-s),2)))
        if progress is not None:
            event=row['events'][-1]
            event['frame']=len(w.snapshots)
            progress(event,views,w.d.qpos.copy())
        if policy in ('visual','strict','stationary') and not allowed:raise Stop
        if policy=='physical' and not contact:raise Stop
    def wait(n):
        for _ in range(n):w.step()
    try:
        travel(w,0,src,150,0,900)
        if fault=='left_miss':wait(600)
        else:fingers(w,0)
        sample('table')
        travel(w,0,src,0,90,700)
        sample('lift')
        slide(w,0,x,y+reach,0,90,-reach)
        if fault=='source_drop':fingers(w,0,False);wait(180)
        sample('present')
        travel(w,1,dst,10*(len(dst)-1),120,350)
        sample('open')
        if fault=='miss':wait(600)
        elif fault.startswith('partial'):
            cut=int(fault[7:] or 1810)
            for t in range(1570,2170):
                w.cmd[1,7:]=w.path[1,min(t,cut),7:]
                w.step()
        else:fingers(w,1)
        sample('grip')
        travel(w,1,dst,120,132,200)
        sample('probe')
        travel(w,1,dst,132,120,200)
        sample('back')
        row['release']=True
        fingers(w,0,False)
        slide(w,0,x,y,0,90,140)
        wait(500)
        sample('alone')
        if fault=='receiver_drop':fingers(w,1,False);wait(200)
        sample('precarry')
        slide(w,1,x,y,0,120,60)
        wait(250)
        sample('carry')
        if place:
            row['carry_score']=bool(all(f==[0,3] and not any(t) for f,t in w.tail[-200:]) and info(w)[1]>45 and row['events'][-3]['xyz'][1]-info(w)[0][1]>40)
            from .rod_trial import build
            dest=x
            if correct:
                from .long_vision import recenter
                dest=recenter(w,gate.hist,x,y)
                row['dx']=round(dest-x,2)
                sample('aligned')
            if correct:
                from .long_vision import lower_path
                lower,release_z=lower_path(w,dest,y+60)
            else:lower,release_z=build(w,dest,y+60,0),55
            row['release_z']=release_z
            travel(w,1,lower,120,release_z,800 if correct else 650)
            sample('lower')
            fingers(w,1,False)
            travel(w,1,lower,release_z,150,800 if correct else 650)
            wait(650)
            sample('placed')
            wait(300)
            sample('settled')
    except Stop:row['halt']=row['events'][-1]['stage']
    except RuntimeError as e:row['error']=str(e)
    finally:rig.rr.close()
    row['score']=bool(row['events'] and row['events'][-1]['stage']=='carry' and all(f==[0,3] and not any(t) for f,t in w.tail[-200:]) and info(w)[1]>45 and row['events'][-3]['xyz'][1]-info(w)[0][1]>40)
    if place:
        p=info(w)[0]
        row['landing_mm']=round(float(np.linalg.norm(np.subtract(p[:2],[x,-60]))),2)
        row['score']=bool(row.get('carry_score') and row['events'][-1]['stage']=='settled' and row['landing_mm']<=30 and all(f==[0,0] and any(t) for f,t in w.tail[-200:]) and np.linalg.norm(np.subtract(p,row['events'][-2]['xyz']))<3)
    if progress is not None:
        np.savez_compressed(folder/'replay.npz',q=np.array(w.snapshots+[w.d.qpos.copy()]))
        row.update(sim_s=round(w.ticks*.001,3),ok=bool(not row.get('halt') and not row.get('error') and row['events'][-1]['stage']==('settled' if place else 'carry')))
        return row
    with (folder/'runs.jsonl').open('a') as f:print(json.dumps(row),file=f)
    print(length,fault,row.get('error',''),row.get('halt',''),row['score'],[(e['stage'],e['state']) for e in row['events'] if not e['visual']],flush=True)
    np.savez_compressed(folder/f'{policy}_{length}_{fault}_{radius}.npz',q=np.array(w.snapshots))
if __name__=='__main__':
    folder=DATA/sys.argv[1];folder.mkdir()
    for spec in sys.argv[2:]:
        l,f,r,live=spec.split(',')
        run(folder,int(l),f,int(live),float(r))
