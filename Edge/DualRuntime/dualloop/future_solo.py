"""Independent physical previews from the unmodified initial scene."""
from .future_zone import *
solo=DATA/'future_solo_v1'
def run_one(seed):
    cool();w,_=init(seed);rig=ColorRig(w);net=Actor(ROOT)
    try:
        d=detect(frame(w,rig),partial=True)['green']
        result={}
        for side in [-1,1,0]:
            dst=dag(seed,side)[1].dst;rs=[]
            if len(d)==1:
                for a in net.generate(vars(d[0]))[0]:
                    r=trial(w,d[0],a,item=items[1],dst=dst)
                    rs.append('ok' if accepted(r) else 'contact' if r['ok'] else r['label'])
                    if accepted(r):break
            result[side]=rs or ['vision']
        (solo/f'{seed}.json').write_text(json.dumps(result))
        print(seed,result,flush=True)
    finally:rig.rr.close()
if __name__=='__main__':
    solo.mkdir(exist_ok=True)
    with ProcessPoolExecutor(3,mp_context=mp.get_context('spawn')) as pool:list(pool.map(run_one,range(17100,17116)))
