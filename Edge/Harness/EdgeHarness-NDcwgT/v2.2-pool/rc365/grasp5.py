from rig import Kitchen,mj,np
import time,sys,json
class Trial:
 def __init__(self):
  self.k=Kitchen('box')
  m=self.k.m
  self.id=m.body('parcel').id;self.inertia=m.body_inertia[self.id].copy()
 def reset(self,offset,mass,shift,mu):
  k=self.k;m=k.m
  m.body_mass[self.id]=mass;m.body_inertia[self.id]=self.inertia*mass/.16
  m.geom_friction[m.body_geomadr[self.id],0]=mu
  mj.mj_setConst(m,k.d)
  k.reset()
  k.d.joint('parcel_free').qpos[1]+=shift
  mj.mj_forward(m,k.d)
  self.offset=offset
  self.pose=(0.,0.,0.)
  self.segment(0,0,0,35)
 def segment(self,j,r,z,n):
  k=self.k
  init=self.pose
  for i in range(1,n+1):
   f=i/n;f=f*f*(3-2*f)
   a,b,c=[x+(y-x)*f for x,y in zip(init,[j,r,z])]
   lo=min(int(a),41)
   k.target[k.arms]=k.path[lo]+(a-lo)*(k.path[lo+1]-k.path[lo])
   k.step([b,0,c,0])
  self.pose=(j,r,z)
 def contacts(self):
  return sorted({b[0] for p in self.k.touch() if 'parcel' in p for b in p if b.startswith(('l_','r_'))})
 def attempt(self,skill):
  t=time.perf_counter();k=self.k
  start=k.d.body('parcel').xpos.copy()
  r=float(start[1]+1.75+self.offset+{'N':0,'F':.22,'B':-.22}[skill])
  self.segment(0,r,0,145)
  self.segment(20,r,0,270)
  self.segment(20,r,0,55)
  grip=self.contacts()
  delta=float(k.d.body('parcel').xpos[1]-(-1.75+k.d.joint('rail').qpos[0]))
  if len(grip)==2:
   self.segment(42,r,.12,225)
   heights=[];touch=0
   for _ in range(100):
    k.step([r,0,.12,0]);touch+=len(self.contacts())==2
    heights.append(float(k.d.body('parcel').xpos[2]-.985))
   height=min(heights)
  else:height=0.;touch=0
  ok=height>.18 and touch>=95
  if not ok:
   if self.pose[0]>20:self.segment(20,r,0,225)
   self.segment(0,r,0,210);self.segment(0,r,0,50)
  return dict(skill=skill,grip=grip,delta_mm=round(delta*1000),min_lift=height,hold_samples=touch,ok=ok,xyz=k.d.body('parcel').xpos.tolist(),motion=time.perf_counter()-t)
if __name__=='__main__':
 a=Trial();a.reset(float(sys.argv[1]),.16,0,1.4)
 for skill in sys.argv[2]:
  z=a.attempt(skill);print(z,flush=True)
  if z['ok']:break
