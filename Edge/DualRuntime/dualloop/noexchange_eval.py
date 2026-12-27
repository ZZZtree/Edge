"""Matched x displacement / no transfer. Same entry point as Qt."""
import json,sys,os,time,traceback
from unittest.mock import patch
from . import shape_run as ui
from .bimanual import Brain,DATA,np
from .shape_scene import create
def main():
    base=DATA/sys.argv[1];base.mkdir()
    os.environ.update(DUAL_STD_LOG=str(base/'brain.log'),DUAL_REQ_LOG=str(base/'requests.jsonl'))
    b=Brain()
    try:
        for seed in range(int(sys.argv[2]),int(sys.argv[3])):
            for dx in (0,60,120):
                for exp,text in [('左','提起左边的物体'),('右','提起右边的物体'),('双','两件都拿起来')]:
                    row=dict(seed=seed,dx=dx,exp=exp)
                    def scene(n,s):
                        w,l=create(n,s)
                        y=np.random.default_rng(n).integers(-30,31,2)
                        w.reset([[dx,int(v)] for v in y])
                        row.update(xy=(w.d.xpos[w.body,:2]*1000).round(1).tolist(),h=[p[1] for p in l])
                        return w,l
                    try:
                        with patch.object(ui,'create',scene):
                            r=ui.run_shape(b,seed,text,base,0,45,lambda a:None,0,0)
                        row.update({k:r.get(k) for k in ['ok','error','raw','run','infer_s','wall_s','status']})
                        row.update(tries=len(r.get('attempts',[])),seen='objects' in r)
                    except Exception as e:
                        traceback.print_exc();row.update(ok=False,error=str(e))
                    with (base/'rows.jsonl').open('a') as f:print(json.dumps(row,ensure_ascii=False),file=f)
                    print(seed,dx,exp,row.get('raw'),row.get('error') or 'ok',row.get('wall_s'),flush=True)
    finally:b.close()
if __name__=='__main__':main()
