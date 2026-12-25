from score import *
from collections import Counter
air=Air()
geom={}
with (out/'screen.jsonl').open('w') as f:
 for r in rows('reference'):
  k=tuple(r['key'])
  if k not in geom:geom[k]=air.measure(k,True)
  a=geom[k]
  print(json.dumps(dict(**r,air=a,qualified=bool(r['ok'] and a['cross_mm']>=-1))),file=f)
  if r['ok']:print(k,a,flush=True)
with (out/'matched.jsonl').open('w') as f:
 for c in range(6):
  m=build(c);cam=Tri(m,c)
  try:
   mid=next(a for a in rows('bench') if a['l']==2 and a['c']==c)
   for l,pre in [('neutral',[0]*6),('as_is',mid['pre']),('no_wait',None)]:
    v=View(cam,f'{l}{c}') if c==2 else None
    r=execute(m,c,mid['key'],pre,v)
    print(c,l,r['grip'],r['minz'],r['ok'],flush=True)
    print(json.dumps(dict(**r,mode=l,frames=v.frames if v else [])),file=f,flush=True)
  finally:cam.close()

