from .future_zone import *
base=DATA/'temporal_v1'
def get(seed):
    cool()
    w,_=init(seed);rig=ColorRig(w)
    try:
        d=detect(frame(w,rig),partial=True)
        assert all(len(d[k])==1 for k in ('orange','green'))
        return [vars(d[k][0]) for k in ('orange','green')]
    finally:rig.rr.close()
if __name__=='__main__':
    with ProcessPoolExecutor(3,mp_context=mp.get_context('spawn')) as pool:
        seeds=range(17100,17116)
        (base/'train_obs.json').write_text(json.dumps(dict(zip(seeds,pool.map(get,seeds)))))
