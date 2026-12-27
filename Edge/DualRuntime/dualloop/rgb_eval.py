from .tidy import setup,DATA,np,json
from .rgb_camera import ColorRig
from .color_perception import detect
def run(seed,span):
    w=setup(seed,2,span=span,rgb=True)
    rig=ColorRig(w)
    try:obs=detect(rig.snap()[0])
    except ValueError as e:return dict(seed=seed,error=str(e))
    finally:rig.rr.close()
    return dict(seed=seed,errors={k:np.round([np.hypot(o.x-x,o.y-y),o.length-l,o.diameter-2*r],2).tolist() for k,(x,y,l,r) in w.items.items() for o in [obs[k]]})
if __name__=='__main__':
    with (DATA/'rgb_location.jsonl').open('w') as f:
        for seed in [42,87,204,111,308,504,701,801,923,1003,1126,1348]:
            r=run(seed,25);print(json.dumps(r),file=f,flush=True);print(seed,r.get('error') or max(x[0] for x in r['errors'].values()))
