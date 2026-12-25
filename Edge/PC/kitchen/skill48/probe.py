import sys
sys.path.insert(0,'rc365')
from open_rig import *
k=OpenStation(8);m=k.m;d=k.d
for name in ['drawer_obj_main','distr_counter_1_main','distr_counter_2_main','piece0']:
 b=m.body(name);g=np.where(m.body_rootid[m.geom_bodyid]==b.id)[0];pts=[]
 for t in g:
  if not m.geom_contype[t] and not m.geom_conaffinity[t]:continue
  mesh=m.mesh(m.geom_dataid[t]);v=m.mesh_vert[mesh.vertadr[0]:mesh.vertadr[0]+mesh.vertnum[0]]
  pts.extend((v@d.geom_xmat[t].reshape(3,3).T+d.geom_xpos[t]-d.body(name).xpos)@d.body(name).xmat.reshape(3,3))
 print(name,b.subtreemass,len(g),np.min(pts,0),np.max(pts,0))
for h in range(36,56):
 b=m.jnt_bodyid[k.idx[h]]
 print(h,m.body(b).name,(d.xpos[b]*1000).round(1),[(i,m.geom_type[i],(d.geom_xpos[i]*1000).round(1).tolist()) for i in np.where(m.geom_bodyid==b)[0] if m.geom_contype[i]])
print([(i,m.site(i).name) for i in range(m.nsite) if m.site(i).name.startswith('r_')][:20])
