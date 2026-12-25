import reference as ref
from score import *
# Post-hoc sensitivity only. Same hand positions as the three model groups.
with (out/'extra.jsonl').open('w') as log:
 air=Air()
 candidates=[posture(n,t,i,o) for n in [2,5] for t,i,o in [(20,45,45),(25,45,45),(30,35,45),(30,40,35),(25,40,35),(30,30,60),(25,35,60),(35,35,45)]]
 for c in [0,1,3,4,5,2]:
  m=build(c)
  for k in candidates:
   g=air.measure(k,True)
   if g['cross_mm']< -1:continue
   r=execute(m,c,k)
   print(json.dumps(dict(**r,air=g)),file=log,flush=True)
   if r['ok']:print('PASS',r,flush=True)
  print('FINISH',c,flush=True)

