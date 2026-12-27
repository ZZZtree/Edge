from policy6 import *
w=setup(9311,1,span=8,rgb=True);rig=ColorRig(w)
idx=w.m.jnt_qposadr[w.m.body_jntadr[w.m.body('p00').id]]
clock=time.perf_counter
for i in range(2995,3100):
 x,y,a=np.random.default_rng(i).uniform([402,356,-42],[468,414,42])
 w.d.qpos[idx:idx+2]=[x*.001,y*.001]
 w.d.qpos[idx+3:idx+7]=[np.cos(np.radians(a/2)),0,0,np.sin(np.radians(a/2))]
 mj.mj_forward(w.m,w.d)
 b=clock();rig.rr.update_scene(w.d,camera='view2');im=rig.rr.render().copy();render=(clock()-b)*1000
 for mode in (['fast','rated'] if i%2 else ['rated','fast']):
  t=clock();act=predict(im,mode);ms=(clock()-t)*1000
  if i>=3000:print(json.dumps([i,mode,render,ms,act]))
rig.rr.close()
