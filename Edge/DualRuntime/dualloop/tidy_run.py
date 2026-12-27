from .tidy import *
from .tidy_sight import TidySight
def transfer(w,rig,c):
    key='t'+str(c)
    x,start,l,r=w.items[key];sign=1 if start>0 else -1
    src=0 if sign==1 else 1;dst=1-src
    y=l/2-50
    a=build(w,x,y+abs(start),0);b=build(w,x,y,0)
    gate=VisualGate(True,True);gate.camera=TidySight(x,sign)
    def check(stage):
        views=rig.snap()
        w.current_views=views
        if src:views=[views[0],views[2],views[1]]
        state=gate.observe(stage,views)
        w.mark(key+'_'+stage)
        w.trace[-1].update(obs=gate.hist[stage],decision=state)
        require(state not in ('UNKNOWN','LOST','UNVERIFIED'),key+'_'+stage+'_'+state)
    blend(w,{src:a[15],dst:b[15]},1300)
    travel(w,src,a,150,0,900);fingers(w,src);check('table')
    travel(w,src,a,0,90,700);check('lift')
    slide(w,src,x,y+abs(start),0,90,-abs(start));check('present')
    travel(w,dst,b,150,120,350);check('open')
    fingers(w,dst);check('grip')
    travel(w,dst,b,120,132,200);check('probe')
    travel(w,dst,b,132,120,200);check('back')
    fingers(w,src,False)
    slide(w,src,x,y,0,90,140)
    wait(w,500);check('alone')
    slide(w,dst,x,y,0,120,100);wait(w,250);check('carry')
    if w.correct:
        error=gate.hist['carry']['xyz'][1][0]-gate.hist['table']['xyz'][1][0]
        error+=x-w.goals[key][0]
        if abs(error)>5:
            x-=float(np.clip(error,-30,30))
            end=build(w,x,y+100,0)
            blend(w,{dst:end[12]},300)
            check('aligned')
    end=build(w,x,y+100,0)
    travel(w,dst,end,120,26,800)
    fingers(w,dst,False);travel(w,dst,end,26,150,800);wait(w,500)
    w.mark(key+'_done')
def run(base,seed,cols,serial=False,correct=0,mixed=0,span=None,observer=None,folder=None):
    path=folder or base/f'{seed}-{cols}-{int(serial)}';path.mkdir()
    w=setup(seed,cols,mixed,span);w.correct=correct
    rig=Rig(w);t=time.monotonic()
    if observer:
        original=w.mark
        def report(label):
            original(label)
            observer(w,rig,label)
            w.current_views=None
        w.mark=report
    r=dict(correct=correct,mixed=mixed,seed=seed,cols=cols,serial=serial)
    try:
        w.mark('start')
        for c in range(cols):
            if serial:
                pair(w,c,(0,));pair(w,c,(1,))
            else:pair(w,c)
        for c in range(cols):transfer(w,rig,c)
    except (RuntimeError,ValueError) as e:r['error']=str(e)
    finally:rig.rr.close()
    earlier={k:w.pos(k) for k in w.items}
    if not r.get('error'):wait(w,300)
    w.mark('final')
    verdict={}
    for k,(x,y,l,rad) in w.items.items():
        p=w.pos(k);goal=w.goals[k]
        dist=round(float(np.linalg.norm(np.subtract(p[:2],goal))),1)
        name='object' if k=='t0' else k
        pairs=[(w.geoms[i],w.geoms[j]) for i,j in w.d.contact.geom if name in (w.geoms[i],w.geoms[j])]
        table=any('table' in a for a in pairs)
        free=not any(b.startswith(('l_','r_')) for a in pairs for b in a)
        stable=not r.get('error') and np.linalg.norm(np.subtract(earlier[k],p))<3
        verdict[k]=dict(dist=dist,table=table,free=free,ok=bool(table and free and stable and dist<=45))
    r.update(items=w.items,goals=w.goals,span=span,wall=round(time.monotonic()-t,2),sim=w.ticks*.001,verdict=verdict,ok=not r.get('error') and all(v['ok'] for v in verdict.values()),trace=w.trace)
    np.savez_compressed(path/'replay.npz',q=np.array(w.snapshots+[w.d.qpos.copy()]))
    (path/'result.json').write_text(json.dumps(r))
    if folder is not None:return r
    with (base/'rows.jsonl').open('a') as f:print(json.dumps(r),file=f)
    print('END',seed,cols,serial,r.get('error'),r['ok'],verdict,flush=True)
if __name__=='__main__':
    root=DATA/sys.argv[1];root.mkdir()
    for spec in sys.argv[2:]:run(root,*map(int,spec.split(',')))
