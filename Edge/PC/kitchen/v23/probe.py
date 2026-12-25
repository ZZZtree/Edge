from pantry import *
from contact import fast_touch
Kitchen.touch=fast_touch
r=Kitchen(START)
print(START,r.m.geom('pack0').size,r.m.joint('rise').range)
for _ in range(80):r.drive()
for src,dst,h0,h1 in [(2,1,0,.16),(1,3,.16,0)]:
 a=Move(r,(0,src,dst))
 for i,(n,l,y,z,phase) in enumerate(a.phases):
  z=h0 if i in (2,3,4) else h1 if i in (7,8) else .265 if i in (5,6) else z
  a.phases[i]=n,l,y,z,phase
 for j in range(2400):
  a.tick()
  if j+1 in [780,1080,1560,1790,2070,2400]:print(j+1,r.xyz(0).round(4),r.xyz(2).round(4),r.touch(0),round(a.drift,4))
 print(a.result(),r.d.contact.geom.tolist()[:12])
