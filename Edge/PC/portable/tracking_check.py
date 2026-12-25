from whole_v2 import *
from brain.tracks import Tracks
def add(r):
 scene(4)(r)
 w=r.find('worldbody')
 for i in [1,2]:
  b=copy.deepcopy(w.find("body[@name='object']"));b.set('name','target'+str(i));w.append(b)
b=Bench(4)
a=Marvin(add);b.m=m=a.m
d=mj.MjData(m)
tracker=Tracks();errors=[];ref={};count=0
try:
 for frame in range(10):
  b.d=d
  for j,name in enumerate(['object','target1','target2']):
   v=d.joint(m.body_jntadr[m.body(name).id]).qpos
   v[:3]=T+np.array([-.1+j*.1,.05-j*.05+.002*frame,.06])
   v[3:]=[2**-.5,0,-2**-.5,0]
  mj.mj_forward(m,d)
  obs=[];keys=[]
  for name in np.random.default_rng(frame).permutation(['object','target1','target2']):
   if frame in (3,4) and name=='target1':continue
   b.mask=m.body_rootid[m.geom_bodyid]==m.body(name).id
   o=b.observe(d)
   if not o:continue
   obs.append(o['xyz']);keys.append(str(name))
   errors.append(float(np.linalg.norm(d.body(name).xpos-o['xyz'])*1000))
  for k,i in zip(keys,tracker.update(obs)):
   if k in ref:assert ref[k]==i
   ref[k]=i;count+=1
 assert len(ref)==3 and count==28
 rec=dict(associated=count,ids=ref,median_mm=float(np.median(errors)),max_mm=max(errors))
 print(rec);(root/'results/tracking.json').write_text(json.dumps(rec))
finally:b.close()

