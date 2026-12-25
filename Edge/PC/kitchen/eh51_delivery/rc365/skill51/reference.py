from station import *
from itertools import product
def wrist(c):
 return [-140,-22,102+max(0,width[c]-31.3)*.80]
def posture(n,t,i,o):
 return (t,)+tuple([i]*(n-1)+[0]*(5-n))+(o,)
def opposed(f):return 'tf' in f and bool(set(f)&{'if','mf','rf','lf'})
def end(a):
 hist=a.trace[-41:]
 z=[v for v,_ in hist];hold=sum(opposed(f) for _,f in hist)
 valid=not a.desk and a.pen<4 and min(x for x,_ in a.trace)>-100
 return dict(valid=bool(valid),hold=hold,minz=min(z),maxz=max(z),desk=a.desk,pen=round(a.pen,3),ok=bool(valid and hold>=39 and min(z)>=90 and max(z)<=110))
def execute(m,c,key,pre=None,obs=None,dx=0,visual=False):
 a=Station(m,c,wrist(c),(dx,0))
 if obs:obs(a,'start')
 if visual:
  x=round(obs.x)
  if abs(x)>3:a.move(220,[x,0,0])
 if pre is not None:a.move(250,cmd=vec(pre))
 a.move(400,[0,0,-120])
 if obs:obs(a,'near')
 a.move(500,cmd=vec(key));a.move(100)
 if obs:obs(a,'close')
 grip=a.trace[-1][1];initial=opposed(grip) and a.pen<4 and not a.desk
 if initial:
  a.move(500,[0,0,100])
  if obs:obs(a,'up')
  if visual and obs.dz!=None and 75<=obs.dz<98 and opposed(a.trace[-1][1]):
   a.move(180,[0,0,min(12,100-obs.dz)])
  a.move(205)
  if obs:obs(a,'hold')
 return dict(c=c,key=key,pre=pre,grip=grip,lift=bool(initial),**end(a))
if __name__=='__main__':
 with (out/'reference.jsonl').open('w') as f:
  for c in [2,0,1,3,4,5]:
   m=build(c)
   print(c,m.body(names[c]+'_main').subtreemass,flush=True)
   for n,i,o in product([5,3,2],[40,30,50],[45,30]):
    r=execute(m,c,posture(n,30,i,o))
    print(json.dumps(r),file=f,flush=True)
    if r['ok']:print('PASS',r,flush=True)
