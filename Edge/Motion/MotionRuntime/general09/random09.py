from scene09 import *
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
from hand09 import names,bottom
def setups(c,m):
 rng=np.random.default_rng(9617)
 for group,(yaw,dx,dy) in enumerate([[int(rng.integers(-75,76)),*rng.integers(-10,11,2).tolist()] for _ in range(8)],4):
  if group==0 and c<6:
   row=next(v for v in rows('axis') if v['c']==c)
   a=spawn(m,c,starts[c])
   for p in row['path']:
    if 'move' in p:a.move(210,p['move']);a.move(60)
   corr=next(r['delta'] for r in rows('trim') if r['c']==c)
   a.move(220,corr);a.move(60)
  else:
   a=Station(m,c,[-140,-22,35+bottom[c]],(dx,dy),yaw=yaw)
   a.move(280)
  a.peak=[0.,0.,0.];a.cross=0
  for dz in [0]:
   b=dup(a);b.stop='';b.branch=True
   b.move(400,[0,0,102+max(0,width[c]-31.3)*.8-155-width[c]/2+dz])
   for i in [2]:
    yield b,dict(c=c,g=group,yaw=yaw,dx=dx,dy=dy,item=items[c],grip=grips[i],i=i,dz=dz,idx=400+c*8+group-4)
def rollout(b,i,j,live=False):
 t=time.perf_counter()
 a=dup(b);p=b.d.xpos[b.b].copy()
 if j and not a.stop:a.move(160,moves[j])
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

def play(b,i,j,record=False):
 if record:b.video=[(0,b.d.qpos.copy(),0.)]
 r=rollout(b,i,j,True)
 if record:
  history=b.video;b.video=None
  return r,history
 return r
if __name__=='__main__':
 with (root/'random09.jsonl').open('w') as f:
  for c in [2,8,9,11,12,14,6,7,10,13,15,0,1,3,4,5]:
   m=build(c)
   for b,k in setups(c,m):
    seq=[];chosen=None;i=k['i'];t=time.perf_counter()
    if not b.stop:
     for j in [0,1,2]:
      r=rollout(b,i,j);seq.append(r)
      if not r['stop'] and r['pair'] and 40<=r['z']<=60:
       chosen=j;break
    ms=round(1000*(time.perf_counter()-t),2)
    base=play(b,i,0)
    live=play(b,i,chosen) if chosen is not None else None
    k.update(seq=seq,selected=chosen,base=base,live=live,ms=ms,approach=b.stop,mass=round(m.body_mass[b.b]*1000,4),width=width[c],length=length[c])
    print(json.dumps(k,ensure_ascii=False),file=f,flush=True)
    print(k['idx'],k['item'],k['g'],k['grip'],base['status'],chosen,live['status'] if live else '-',flush=True)
