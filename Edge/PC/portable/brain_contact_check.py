from brain_guard import *
class B(Extended):
 def plan(self,k,obs,offset=0):return super().plan(k,obs,self.off*.001)
class P(Program):
 def tracking_error(self):
  e=super().tracking_error()
  if self.stage in ('descend','close','lift'):
   d=self.d
   contacts=[(self.m.body(self.m.geom_bodyid[x.geom1]).name,self.m.body(self.m.geom_bodyid[x.geom2]).name) for x in d.contact]
   geom=np.flatnonzero(self.b.mask)[0]
   def near(prefix,target):
    return round(1000*min(mj.mj_geomDistance(self.m,d,j,target,.2,None) for j in range(self.m.ngeom) if self.m.geom_contype[j] and self.m.body(self.m.geom_bodyid[j]).name.startswith(prefix)),2)
   print(self.stage,round(e,4),[near(f,geom) for f in ('r_tf','r_if')],near('r_',3),set(contacts))
  return e
b=B(1);b.seed=901
for k,h in [('A',0),('B',0),('B',5),('B',10),('B',15),('B',20),('B',25),('B',30)]:
 b.reset(dict(pose=pose(1,9)));b.off=h
 p=P(b,b.observe(b.d),'PD'+k+'LXH')
 r=p.test();print(k,h,r['reason'],r['sim'],r['audit_ok'])
b.close()
