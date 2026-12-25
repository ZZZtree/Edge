import sys
sys.path.insert(0,'rc365/skill51')
from hand09 import *
for c in [6,7,12,15]:
 m=build(c);b=m.body(names[c]+'_main').id;d=init(m)
 j=d.joint(m.body_jntadr[b]);j.qpos[:]=[0,0,0,1,0,0,0];mj.mj_forward(m,d)
 v=[]
 for g in np.where(m.geom_bodyid==b)[0]:
  if m.geom_group[g]!=0:continue
  mesh=m.mesh(m.geom_dataid[g]);v.extend(m.mesh_vert[mesh.vertadr[0]:mesh.vertadr[0]+mesh.vertnum[0]]@d.geom_xmat[g].reshape(3,3).T+d.geom_xpos[g])
 v=np.array(v)*1000;print(c,v.min(0),v.max(0),m.body_mass[b],flush=True)
