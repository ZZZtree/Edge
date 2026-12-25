"""Same 7 candidate cap, 3 original + 4 alternate vs 7 original."""
from dualloop.probe24 import *
import dualloop.table as table
options=table.options
def compare(n):
    preferred='B' if order(n).width<=25 else 'A'
    def limited(b,o,k,action,policy):
        return options(b,o,k,action,policy)[:3 if k==preferred else 4]
    table.options=limited
    try:return one(n)
    finally:table.options=options
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2) as pool, (p/'equal24.jsonl').open('w',encoding='utf8') as f:
        for r in pool.map(compare,[n for n in range(1080,1107) if sample(n)[3]!='立放']):
            print(json.dumps(r,ensure_ascii=False,default=float),file=f,flush=True)
            print(r['seed'],r['status'],flush=True)
