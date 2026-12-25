"""Repeat on the next 27-scene block, with interleaved order."""
from dualloop.equal24 import *
def pair(n):
    fns=[one,compare] if n%2 else [compare,one]
    return {fn.__name__:fn(n) for fn in fns}
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2) as pool, (p/'validate24.jsonl').open('w',encoding='utf8') as f:
        for r in pool.map(pair,[n for n in range(1107,1134) if sample(n)[3]!='立放']):
            print(json.dumps(r,ensure_ascii=False,default=float),file=f,flush=True)
            print(r['one']['seed'],r['one']['status'],r['compare']['status'],flush=True)
