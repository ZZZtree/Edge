from .rgb_table import DATA,run,json
import sys
base=DATA/sys.argv[1];base.mkdir()
for spec in sys.argv[2:]:
    seed,span,mode,p,d,f=spec.split(',')
    r=run(base/spec,int(seed),int(span),mode,double=int(d),prefetch=int(p),fault=f)
    row={k:r.get(k) for k in ['seed','span','mode','error','scores','wall','sim','chunks','wait']}
    row.update(spec=spec)
    with (base/'rows.jsonl').open('a') as out:print(json.dumps(row),file=out)
