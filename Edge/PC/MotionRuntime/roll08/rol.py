from scene04 import *
import copy
def rows(k):return list(map(json.loads,(root/(k+'.jsonl')).read_text().splitlines()))
def dup(a):
 b=copy.copy(a);b.d=copy.copy(a.d);b.trace=[];b.peak=a.peak.copy();return b
def opp(h):return 'tf' in h and bool(set(h)&{'if','mf','rf','lf'})
def held(a):
 hist=a.trace[-41:]
 return bool(len(hist)==41 and all(90<=z<=110 for z,h in hist) and sum(opp(h) for z,h in hist)>=39)
moves=[[0,0,0],[5,0,0],[-5,0,0],[0,5,0],[0,-5,0],[0,0,5],[0,0,-5],[20,0,0],[-20,0,0]]
grips=['拇食二指','拇食中三指','五指']
keys=[[30,50,0,0,0,45],[30,50,50,0,0,45],[30,40,40,40,40,45]]
def cases():
 rng=np.random.default_rng(807)
 for split in ['original','jitter']:
  for row in rows('axis'):
   c=row['c'];m=build(c);a=spawn(m,c,starts[c])
   for p in row['path']:
    if 'move' in p:a.move(210,p['move']);a.move(60)
   corr=next(r['delta'] for r in rows('trim') if r['c']==c)
   noise=rng.integers(-10,11,2).tolist()+[0] if split=='jitter' else [0]*3
   a.move(220,np.add(corr,noise));a.move(60)
   a.peak=[0.,0.,0.];a.cross=0
   for dz in [0,10]:
    b=dup(a);b.stop='';b.branch=True
    b.move(400,[0,0,102+max(0,width[c]-31.3)*.8-155-width[c]/2+dz])
    assert not b.stop
    for i in range(3):
     yield b,dict(split=split,c=c,item=items[c],grip=grips[i],i=i,dz=dz,noise=noise)
def rollout(b,i,j,live=False):
 t=time.perf_counter()
 a=dup(b);p=b.d.xpos[b.b].copy()
 if j:a.move(160,moves[j])
 if not a.stop:a.move(500,cmd=vec(keys[i]))
 if not a.stop:a.move(100)
 if not a.stop and not opp(a.trace[-1][1]):a.stop='未夹持'
 r=dict(j=j,gate=a.stop,depth=round(a.peak[2],4),drift=round(float(np.linalg.norm(a.d.xpos[a.b,:2]-p[:2])*1000),2),contact=sum(opp(h) for z,h in a.trace[-20:]))
 if not a.stop:
  if not live:a.cut=250
  a.move(500,[0,0,100])
 if not live:
  r.update(z=a.trace[-1][0],pair=opp(a.trace[-1][1]),stop=a.stop,ms=round((time.perf_counter()-t)*1000,3))
  return r
 if not a.stop:a.move(205)
 if not a.stop and not held(a):a.stop='抬升失败'
 if not a.stop:
  xy=a.d.xpos[a.b,:2].copy()
  a.move(600,[100,0,0])
  if not a.stop:a.move(205)
  err=float(np.linalg.norm((a.d.xpos[a.b,:2]-xy)*1000-[100,0]))
  r['err']=round(err,3)
  if not a.stop and (not held(a) or min(z for z,h in a.trace[-161:])<90 or err>15):a.stop='搬运失败'
 r.update(status=a.stop or '成功',wall=round((time.perf_counter()-t)*1000,2),sim=len(a.trace)*5,xyz=((a.d.xpos[a.b]-p)*1000).round(3).tolist())
 return r
def ranking(seq):
 return sorted([r for r in seq if not r['stop']],key=lambda r:(not r['pair'],abs(50-r['z']),-r['contact'],r['drift'],r['j']))
if __name__=='__main__':
 with (root/'pre.jsonl').open('w') as f:
  for idx,(b,k) in enumerate(cases()):
   seq=[rollout(b,k['i'],j) for j in range(len(moves))]
   rank=ranking(seq)
   k.update(idx=idx,seq=seq,rank=[r['j'] for r in rank])
   print(json.dumps(k,ensure_ascii=False),file=f,flush=True)
   print(idx,k['item'],k['rank'],flush=True)
