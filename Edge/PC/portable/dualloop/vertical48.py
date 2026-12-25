"""Only change camera orientation. No post-failure hand substitution."""
from dualloop.probe24 import *
def fixed(n):
    os.environ["CROWD_HEAD"]="vertical"
    o=replace(order(n),timeout=180)
    code='近降'+('捏' if o.width<=25 else '握')+'升'+o.goal
    e=Engine(lambda req:code,execute)
    try:r=e.submit(o).result()
    finally:e.close()
    assert r['status'] in ('done','failed') and r['result']['head_forward']==[0,0,-1],r
    return dict(seed=n,order=o.text,goal=o.goal,plan=code,**r)
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3) as pool, (p/'vertical48.jsonl').open('w',encoding='utf8') as f:
        for r in pool.map(fixed,[n for n in range(1080,1134) if sample(n)[3]!='立放']):
            print(json.dumps(r,ensure_ascii=False,default=float),file=f,flush=True)
            print(r['seed'],r['status'],flush=True)
