"""Target marker tracks a desired wrist pose, not a grasped object."""
from motion.runtime import *
from pathlib import Path
import json
def scene(root):
 w=root.find('worldbody')
 # mocap marker reports desired wrist position via fixed, calibrated camera projections.
 mark=ET.SubElement(w,'body',mocap='true',name='marker',pos='.52 -.42 .31')
 ET.SubElement(mark,'geom',name='beacon',type='sphere',size='.012',rgba='1 .1 .1 1',contype='0',conaffinity='0',group='5')
 for i,(p,axes) in enumerate([('.4 -1 .2','1 0 0 0 0 1'),('1 -.4 .2','0 1 0 0 0 1'),('.4 -.4 .9','1 0 0 0 1 0')]):
  ET.SubElement(w,'camera',name='v'+str(i),pos=p,xyaxes=axes,**({'projection':'orthographic'} if mj.__version__.startswith('4') else {'orthographic':'true'}),fovy='.6')
a=Runtime(scene)
m=a.m
opt=mj.MjvOption();opt.geomgroup[:]=0;opt.geomgroup[5]=1
def sense():
 v=[]
 for j in range(3):
  rr.update_scene(a.d,camera='v'+str(j),scene_option=opt)
  seg=rr.render()
  y,x=np.nonzero((seg[:,:,0]==m.geom('beacon').id)&(seg[:,:,1]==mj.mjtObj.mjOBJ_GEOM))
  if len(x)<3:return None
  v.append([(x.mean()-159.5)*.0025,(119.5-y.mean())*.0025])
 return np.array([.4+(v[0][0]+v[2][0])/2,-.4+(v[1][0]+v[2][1])/2,.2+(v[0][1]+v[1][1])/2]),a.d.time
seed=(.35,-.8,.1,-.8,0.,0.,0.)
trials=[]
with mj.Renderer(m,width=320,height=240) as rr:
 rr.enable_segmentation_rendering()
 for dx in [-.03,-.02,.015,.025]:
  for correction in [False,True]:
   a.reset()
   assert a.run([Request('ready','joint','r',seed)])['status']['ready']=='done'
   q=a.command.copy();q[28]-=.17;a.a.fk(q);p,rot=a.a.pose('r')
   desired=p+np.array([dx,0,0])
   req=Request('track','pose','r',tuple(p)+tuple(rot))
   def update(obs):
    a.d.mocap_pos[0]=desired;mj.mj_forward(m,a.d)
    return a.observe_and_replan(req,sense) if correction else req
   t=clock()
   result=a.revise(req,.4,update)
   assert result['status']['track']=='done',result
   actual=a.d.body('r_arm_link7').xpos
   trials.append(dict(dx_mm=dx*1000,servo=correction,error_mm=float(np.linalg.norm(actual-desired)*1000),wall_ms=(clock()-t)*1000))
 print(trials)
(Path(__file__).parent/'results/servo.json').write_text(json.dumps(trials,indent=2))

