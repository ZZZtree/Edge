"""Guarded transfer of a single free cylinder. Simulation only."""
from .rod_trial import build,mirror,travel,fingers,scene,fit,target,info,gate,require,grip,np,sys
from .dual_offset import DATA
from .bimanual import execute
import time,json,uuid,re

def slide(w,j,x,y,roll,z,delta):
    q=w.cmd[j,:7].copy()
    for d in np.linspace(0,delta,int(abs(delta)/10)+1)[1:]:
        error,p=fit(w,target(w,1570,x,y+d,z-210.55,roll,j=j),q,j)
        require(error<.45 and np.max(abs(p-q))<.25,'slide_ik')
        for t in np.linspace(0,1,36)[1:]:
            w.cmd[j,:7]=q+(p-q)*t
            w.step()
        q=p

def ready(length=390,radius=24.5,x=435,reach=60):
    w=scene(length,radius,x,reach)
    y=max(125,length/2-50)
    src=build(w,x,y+reach,0)
    dst=build(w,x,y,0,180 if radius<24 else 150)
    w.home[:,7:]=w.path[:,1570,7:]
    w.home[0,:7]=src[-1];w.home[1,:7]=mirror(dst[-1])
    w.reset((x-435,reach))
    w.transfer=src,dst,x,y,reach
    return w

def steps(miss=False,z=120):
    def lift(w):
        src=w.transfer[0]
        travel(w,0,src,150,0,900)
        fingers(w,0)
        gate(w,grip(w,0),'left_closed')
        travel(w,0,src,0,90,700)
        gate(w,grip(w,0) and info(w)[1]>60 and not any(f[1] for f,_ in w.tail),'left_only')
    def present(w):
        _,_,x,y,reach=w.transfer
        def guard(b):
            require(not any(b.tail[-1][1]) and any(f[0]==3 for f,_ in b.tail[-12:]),'source_lost')
        w.monitor=guard
        slide(w,0,x,y+reach,0,90,-reach)
        gate(w,grip(w,0) and info(w)[1]>50,'presented')
    def receive(w):
        travel(w,1,w.transfer[1],(len(w.transfer[1])-1)*10,z,350)
        if miss:
            for _ in range(600):w.step()
        else:fingers(w,1)
        gate(w,grip(w,0) and grip(w,1) and info(w)[1]>55,'both_verified')
    def release(w):
        _,_,x,y,_=w.transfer
        require(grip(w,0) and grip(w,1),'stale')
        def guard(b):
            require(not any(b.tail[-1][1]) and any(f[1]==3 for f,_ in b.tail[-12:]),'receiver_lost')
        w.monitor=guard
        w.events.append(dict(event='begin_release',tick=w.ticks))
        fingers(w,0,False)
        slide(w,0,x,y,0,90,140)
        def alone(b):
            guard(b)
            for a,c in b.d.contact.geom:
                pair=(b.geoms[a],b.geoms[c])
                require(not ('object' in pair and any(s.startswith('l_') for s in pair)),'left_contact')
        w.monitor=alone
        for _ in range(500):w.step()
        gate(w,all(f==[0,3] for f,t in w.tail[-200:]) and info(w)[1]>50,'right_only')
    def carry(w):
        _,_,x,y,_=w.transfer
        before=info(w)[0][1]
        slide(w,1,x,y,0,z,60)
        for _ in range(250):w.step()
        gate(w,grip(w,1) and info(w)[1]>45 and before-info(w)[0][1]>40 and
             all(f==[0,3] and not any(t) for f,t in w.tail[-200:]),'carried')
    # bimanual.execute clears monitors at node boundaries; re-arm the previous guard.
    def wrap(fn):
        def stage(w):
            w.monitor=getattr(w,'transfer_monitor',None)
            fn(w)
            w.transfer_monitor=w.monitor
            w.events.append(dict(event=fn.__name__+'_pose',tick=w.ticks,pose=info(w)))
        return stage
    return [(fn.__name__,wrap(fn),[0,1]) for fn in (lift,present,receive,release,carry)]

def play(w,path,miss=False,z=120):
    path.mkdir(parents=True)
    start=time.monotonic()
    result=dict(ok=False,miss=miss,z=z)
    try:
        execute(w,steps(miss,z),path)
        result['ok']=True
    except RuntimeError as e:result['error']=str(e)
    result.update(events=w.events,sim_s=w.ticks*.001,wall_s=time.monotonic()-start,pose=info(w))
    np.savez_compressed(path/'replay.npz',q=np.array(w.snapshots+[w.d.qpos.copy()]))
    (path/'result.json').write_text(json.dumps(result,indent=2))
    return result

if __name__=='__main__':
    for i,(length,radius,x,reach,miss) in enumerate([(390,24.5,435,60,False),(390,24.5,435,60,True),(390,24.5,435,0,False),(350,24.5,435,60,False),(310,24.5,435,60,False),(390,23,435,60,False),(390,26,435,60,False)]):
        try:
            w=ready(length,radius,x,reach)
            r=play(w,DATA/sys.argv[1]/str(i),miss)
            print(i,r.get('error','ok'),r['pose'],r['sim_s'],flush=True)
        except RuntimeError as e:print(i,e)
