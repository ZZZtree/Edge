import numpy as np,json
for file in ('paired','pressure'):
 rows=[json.loads(l)for l in open(file+'.jsonl')]
 for m in sorted({r['mode']for r in rows}):
  batch=[r for r in rows if r['mode']==m]
  a=[v for r in batch for v in r['vs']]
  print(file,m,'avg dispatch/service/backlog ms',np.round([np.mean([v['dispatch']for v in a]),np.mean([v['service']for v in a]),np.mean([v['age']-v['service']for v in a])],2),'contended',sum(r['stats'][3]for r in batch))
