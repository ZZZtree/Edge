"""Second family: subsequent skill requires a particular wrist yaw for regrasp."""
from .future_zone import *
root2=DATA/'future_grip_v1'
def episode(seed):
    cool()
    dest=root2/f'{seed}.json'
    if dest.exists():return
    net=Actor(ROOT);w,specs=init(seed);rig=ColorRig(w)
    try:
        rgb=detect(frame(w,rig),partial=True)['orange']
        dst=(int(np.random.default_rng(seed).integers(412,439)),295)
        row=dict(seed=seed,visible=len(rgb)==1,staging=dst,specs=specs,first={},cases=[])
        if len(rgb)==1:
            prior=rgb[0];states={};views={}
            for k in [0,1,-1]:
                z=clone(w)
                b=act(z,net,prior,0,dst,(dst[0]+k*30,dst[1]))
                row['first'][k]=b
                if b['ok']:
                    states[k]=z
                    o,_=estimate(frame(z,rig),vars(prior),dst,True)
                    if o:views[k]=o
            for yaw in [-15,15]:
                # Decision inputs only from current preview, no future outcome available.
                available=list(states)
                checks={}
                for k,o in views.items():
                    checks[k]=[]
                    for a in net.generate(vars(o))[0]:
                        try:path(model()[0],o,a,yaw)
                        except (RuntimeError,ValueError):checks[k].append(False)
                        else:checks[k].append(True)
                options=[k for k in available if any(checks.get(k,[]))]
                base_choice=available[0] if available else None
                chosen=options[0] if options else base_choice
                cache={}
                for mode,k in [('forward',base_choice),('back',chosen)]:
                    if k not in cache:
                        r=dict(k=k,reason='first' if k is None else 'vision',labels=[])
                        if k in views:
                            z=clone(states[k]);o=views[k]
                            for a in net.generate(vars(o))[0]:
                                kw=dict(item=items[0],yaw=yaw,dst=(435,480))
                                b=trial(z,o,a,**kw)
                                r['labels'].append('ok' if accepted(b) else 'contact' if b['ok'] else b['label'])
                                if accepted(b):
                                    live=trial(z,o,a,live=True,**kw)
                                    assert accepted(live)
                                    r.update(reason='ok',err=live['err']);break
                            else:r['reason']='ik' if r['labels']==['ik','ik'] else 'grasp_or_place'
                        cache[k]=r
                    row['cases'].append(dict(yaw=yaw,mode=mode,checks=checks,**cache[k]))
        dest.write_text(json.dumps(row))
        print(seed,[(x['yaw'],x['k'],x['reason']) for x in row['cases']],flush=True)
    finally:rig.rr.close()
if __name__=='__main__':
    root2.mkdir(exist_ok=True)
    with ProcessPoolExecutor(4,mp_context=mp.get_context('spawn')) as pool:list(pool.map(episode,range(17200,17212)))
