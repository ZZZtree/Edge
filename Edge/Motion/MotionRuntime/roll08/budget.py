from rol import *

def newcases():
 rng=np.random.default_rng(81242)
 for split in ['a','b','c']:
  for row in rows('axis'):
   c=row['c'];m=build(c);a=spawn(m,c,starts[c])
   for p in row['path']:
    if 'move' in p:a.move(210,p['move']);a.move(60)
   corr=next(r['delta'] for r in rows('trim') if r['c']==c)
   noise=rng.integers(-10,11,2).tolist()+[0]
   a.move(220,np.add(corr,noise));a.move(60)
   a.peak=[0.,0.,0.];a.cross=0
   for dz in [0,10]:
    b=dup(a);b.stop='';b.branch=True
    b.move(400,[0,0,102+max(0,width[c]-31.3)*.8-155-width[c]/2+dz])
    assert not b.stop
    for i in range(3):
     yield b,dict(split=split,c=c,item=items[c],grip=grips[i],i=i,dz=dz,noise=noise)

with (root/'budget.jsonl').open('w') as f:
 for idx,(b,k) in enumerate(newcases()):
  t=time.perf_counter()
  seq=[];chosen=None
  for j in [0,1,2]:
   r=rollout(b,k['i'],j);seq.append(r)
   if not r['stop'] and r['pair'] and 40<=r['z']<=60:
    chosen=j;break
  wall=round((time.perf_counter()-t)*1000,2)
  base=rollout(b,k['i'],0,True)
  live=rollout(b,k['i'],chosen,True) if chosen is not None else None
  k.update(seq=seq,selected=chosen,base=base,live=live,ms=wall)
  print(json.dumps(k,ensure_ascii=False),file=f,flush=True)
  print(idx,k['item'],chosen,base['status'],live['status'] if live else '-',flush=True)
