from score import *
passes=[r for r in rows('screen') if r['qualified']]
with (out/'feedback.jsonl').open('w') as f:
 for r in passes:
  c=r['c'];m=build(c);cam=Tri(m,c)
  try:
   for dx in [0,-12,12,-7,6]:
    for mode in ['fixed','visual']:
     v=View(cam,f'vis{c}_{dx}_{mode}')
     a=execute(m,c,r['key'],None,v,dx,mode=='visual')
     print(dx,mode,v.x,a['minz'],a['ok'],flush=True)
     print(json.dumps(dict(**a,dx=dx,mode=mode,frames=v.frames)),file=f,flush=True)
  finally:cam.close()
