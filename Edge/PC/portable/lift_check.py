from whole import *
data=list(map(json.loads,(root/'results/whole.jsonl').read_text(encoding='utf8').splitlines()))
with (root/'results/paired_lift.jsonl').open('w') as f:
 for r in data:
  if not r['result']:continue
  b=Bench(r['idx']//6)
  try:
   b.reset(r)
   if len(r['trace'])==2:
    for _ in range(20):b.step(b.d,b.start,np.zeros(20))
   k=r['trace'][-1]['k']
   obs=r['obs']
   x=b.run(k,obs,'full')
   print(json.dumps(dict(idx=r['idx'],actual=r['ok'],lift=x)),file=f,flush=True)
  finally:b.close()

