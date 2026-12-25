from pantry import *
from contact import fast_touch
Kitchen.touch=fast_touch
r=Kitchen((None,2,0,1))
print(START,r.m.geom('pack0').size,r.m.joint('rise').range)
for _ in range(80):r.drive()
for src,dst,h0,h1 in [(2,1,0,.171),(3,1,0,.331),(1,3,.32,0)]:
 item=0 if src==2 else 1; a=Move(r,(item,src,dst))
 for i,(n,l,y,z,phase) in enumerate(a.phases):
  z=h0 if i in (2,3,4) else h1 if i in (7,8) else .336 if i in (5,6,9,10) else z
  a.phases[i]=n,l,y,z,phase
 for j in range(2400):
  a.tick()
  if j+1 in [780,1080,1560,1790,2070,2400]:print(j+1,r.xyz(item).round(4),r.xyz(2).round(4),r.touch(item),round(a.drift,4))
 print(a.result(),r.d.contact.geom.tolist()[:12])
