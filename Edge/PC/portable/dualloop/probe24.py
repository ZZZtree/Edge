"""PC MuJoCo. Fixed plans + a forced opposite grip on failure. No LLM."""
from pathlib import Path
import sys,os
os.environ.update(CROWD_HEAD='forward45',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p/'rig45'))
import mujoco as mj
if not hasattr(mj.MjModel,'cam_orthographic'):
    mj.MjModel.cam_orthographic=property(lambda m:m.cam_projection)
import crowded,raw_pose,wrist_rig
assert Path(crowded.__file__).parent==p/'rig45'
from dualloop.demo import *
from dataclasses import replace
def one(n):
    o=replace(order(n),timeout=180)
    code='近降'+('捏' if o.width<=25 else '握')+'升'+o.goal
    def planner(req):
        if '预演' in req['text']:return code.translate(str.maketrans('握捏','捏握'))
        return code
    e=Engine(planner,execute)
    try:r=e.submit(o).result()
    finally:e.close()
    assert r['status'] in ('done','failed'),r
    return dict(seed=n,order=o.text,goal=o.goal,plan=code,**r)
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2) as pool, (p/'probe24.jsonl').open('w',encoding='utf8') as f:
        for r in pool.map(one,[n for n in range(1080,1107) if sample(n)[3]!='立放']):
            print(json.dumps(r,ensure_ascii=False,default=float),file=f,flush=True)
            print(r['seed'],r['status'],flush=True)


