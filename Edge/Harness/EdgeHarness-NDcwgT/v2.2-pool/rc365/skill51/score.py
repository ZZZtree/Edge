from reference import *
from tri import Tri
def rows(name):return list(map(json.loads,(out/(name+'.jsonl')).read_text().splitlines()))
class Air:
 def __init__(self):
  m=self.m=build(None,False);self.d=init(m)
  self.tips=[tip(m,self.d,j) for j in range(5)]
  self.parts={}
  for j in range(m.ngeom):
   if m.geom_contype[j]:
    name=m.body(m.geom_bodyid[j]).name.split('_')[1]
    if name!='arm':self.parts.setdefault(name,[]).append(j)
 def measure(self,key,simulate=False):
  m=self.m;d=self.d
  if simulate:
   d=init(m)
   for n in range(145):step(m,d,vec(key)*min(1,(n+1)/100))
  else:d.qpos[:]=vec(key)
  mj.mj_forward(m,d)
  def dist(i,j):return mj.mj_geomDistance(m,d,i,j,1,None)*1000
  gap=dist(*self.tips[:2])
  if not simulate:return gap
  cross=min(dist(g,h) for i,l in self.parts.items() for j,r in self.parts.items() if i<j for g in l for h in r)
  return dict(gap=round(gap,2),cross_mm=round(cross,2),error_deg=round(float(np.max(abs(np.rad2deg(d.qpos-vec(key))))),3))
 def aperture(self,n,w):
  candidates=[posture(n,t,i,45) for t in range(0,36,5) for i in range(0,61,2)]
  return min(candidates,key=lambda k:abs(self.measure(k)-w))
skills={'两指捏':posture(2,30,50,45),'三指捏':posture(3,30,50,45),'包握':posture(5,30,40,45),'侧捏':posture(2,30,50,30),'球握':posture(5,30,30,45)}
def convert(a,r):
 c=r['case'];l=r['level'];text=r['raw'];pre=None;opening=None
 if l==1:key=tuple(map(int,re.findall('[0-9]+',text)))
 elif l==2:
  n={'拇食':2,'拇食中':3,'五指':5}[text.split()[0]]
  opening=int(re.search('[0-9]+',text)[0]);pre=a.aperture(n,opening)
  key=posture(n,30,40 if n==5 else 50,45)
 else:key=skills[text]
 return dict(c=c,l=l,text=text,key=key,pre=pre,opening=opening,air=a.measure(key,True),preair=a.measure(pre,True) if pre else None)
class View:
 def __init__(self,cam,tag):
  self.cam=cam;self.tag=tag;self.frames=[]
 def __call__(self,a,stage):
  name=self.tag+'_'+stage
  v=self.cam.read(a,name)
  if not self.frames:self.x=v['x'];self.z=v['z']
  self.dz=round(v['z']-self.z,2) if v['z']!=None and self.z!=None else None
  self.frames.append(dict(**v,name=name,stage=stage,dz=self.dz,t=len(a.trace)*5,truth=a.trace[-1] if a.trace else [0,[]]))
if __name__=='__main__':
 a=Air()
 plans=[convert(a,r) for r in rows('plans')]
 for c in range(6):
  refs=[r for r in rows('reference') if r['c']==c]
  r=max(refs,key=lambda r:(r['ok'],r['valid'],r['hold'],r['minz'] if r['lift'] else -500,-r['pen']))
  plans.append(dict(c=c,l=0,text='参考搜索',key=r['key'],pre=None,opening=None,air=a.measure(r['key'],True),preair=None))
 (out/'air.json').write_text(json.dumps(plans,ensure_ascii=False))
 with (out/'bench.jsonl').open('w') as f:
  for c in range(6):
   m=build(c);cam=Tri(m,c)
   try:
    for p in sorted([x for x in plans if x['c']==c],key=lambda a:a['l']):
     v=View(cam,f"s{c}_{p['l']}")
     r=execute(m,c,p['key'],p['pre'],v)
     print(c,p['l'],r['grip'],r['pen'],r['minz'],r['ok'],flush=True)
     print(json.dumps(dict(**p,result=r,frames=v.frames),ensure_ascii=False),file=f,flush=True)
   finally:cam.close()

