from marvin import *
r=Robot()
for a,b in [(0,0),(0,20),(20,20),(20,42),(42,42),(42,20),(20,0)]:
 for j in range(200):
  v=(j+1)/200;r.waypoint(a+(b-a)*v*v*(3-2*v));r.step(5)
  if j in (99,199):
   print(a,b,j,r.d.body("payload").xpos.round(4),r.d.body("l_arm_link7").xpos.round(4),len(r.d.contact),r.contacts(),np.count_nonzero(r.d.sensordata),r.d.sensordata.max().round(4))
   if j==199: print(set(tuple(r.m.body(r.m.geom(int(k)).bodyid[0]).name for k in c.geom) for c in r.d.contact))
