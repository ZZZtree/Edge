import sys
sys.path.insert(0,'rc365/skill51')
from station13 import *
m=build(4,side=True);a=Station(m,4,[0,0,160]);d=a.d
print(bottom,width)
for angle in [0,15,25,35,40,50]:
 a.move(300,cmd=vec([int(angle*.75),angle,angle,angle,angle,45 if angle else 0]))
 print(angle,np.round((d.geom_xpos[[tip(m,d,i) for i in range(5)]]-d.qpos[:3])*1e3).astype(int).tolist())
 if angle==0:
  for j in range(m.ngeom):
   g=m.geom(j)
   if g.contype[0] and m.geom_bodyid[j] and m.geom_bodyid[j]!=a.b:
    print(m.body(m.geom_bodyid[j]).name,g.type,np.round(1000*(d.geom_xpos[j]-d.qpos[:3])).astype(int),np.round(g.size*1000).astype(int))
