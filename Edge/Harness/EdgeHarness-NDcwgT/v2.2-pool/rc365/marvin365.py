from pathlib import Path
import json,sys,xml.etree.ElementTree as E
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import marvin as v
from marvin import mj,np
joint='stack_4_main_group_2_slidejoint'
def build():
 a=E.parse(here/'kitchen.xml').getroot()
 for b in a.find('asset'):
  if b.get('file'):b.set('file',str(here/b.get('file')))
 a.find('compiler').attrib.update(balanceinertia='true',meshdir=str(v.BASE.parent.parent/'meshes'))
 a.findall('option')[-1].attrib.update(timestep='.001',integrator='implicit',iterations='50')
 E.SubElement(a.find('visual'),'global',offwidth='960',offheight='640')
 def attach(root,w,table,payload):
  base=E.SubElement(a.find('worldbody'),'body',name='marvin_rail',pos='3.86466 -1.69 .94',quat='.70710678 0 0 .70710678',childclass='marvin')
  E.SubElement(base,'inertial',pos='0 0 0',mass='5',diaginertia='.12 .12 .12')
  E.SubElement(base,'joint',type='slide',name='rail',axis='1 0 0',range='0 .4',damping='180')
  for b in w:
   if b not in (table,payload) and b.tag in ('body','geom') and b.get('name')!='floor':base.append(b)
  default=root.find('default');default.set('class','marvin')
  E.SubElement(a,'default').append(default)
  root.find("asset/mesh[@name='base_link']").set('scale','1 1 .9')
  a.find('asset').extend(root.find('asset').findall('mesh'))
  a.find('actuator').extend(root.find('actuator'))
  for inc in root.findall('include'):a.append(inc)
  raise StopIteration
 try:v.make_model(attach)
 except StopIteration:pass
 return mj.MjModel.from_xml_string(E.tostring(a,encoding='unicode'))
class Kitchen:
 def __init__(self):
  self.m=m=build()
  self.d=d=mj.MjData(m)
  self.idx=m.actuator_trnid[:,0]
  self.q=m.jnt_qposadr[self.idx]
  self.f=m.jnt_dofadr[self.idx]
  self.ids={m.joint(i).name:k for k,i in enumerate(self.idx)}
  self.arms=[self.ids[n] for s in 'lr' for n in v.arm_names(s)]
  self.path=np.loadtxt(here.parent/'grasp.csv',delimiter=',')
  self.reset()
 def reset(self):
  d=self.d;m=self.m
  mj.mj_resetData(m,d)
  pose=json.loads((here/'pose.json').read_text())
  for i in range(m.njnt):
   n=m.joint(i).name
   if n in pose:d.joint(n).qpos[:]=pose[n]
  self.target=np.zeros(56)
  self.target[self.arms]=self.path[0]
  self.target[self.ids['neck_2_joint']]=.38
  d.qpos[self.q]=self.target
  d.ctrl[:]=self.target
  mj.mj_forward(m,d)
 def step(self,x):
  d,m=self.d,self.m
  d.ctrl[:]=np.clip(self.target+d.qfrc_bias[self.f]/m.actuator_gainprm[:,0],*m.actuator_ctrlrange.T)
  r=d.joint('rail')
  r.qfrc_applied[:]=np.clip(5500*(x-r.qpos)-350*r.qvel,-100,100)
  mj.mj_step(m,d,nstep=5)
  if np.any(d.warning.number):raise RuntimeError('physics warning')
 def touch(self):
  m=self.m
  pairs=[]
  for c in self.d.contact:
   names=[m.body(m.geom_bodyid[i]).name for i in c.geom]
   if any(n.startswith(('l_','r_')) for n in names):pairs.append(tuple(names))
  return set(pairs)
 def opening(self):return -float(self.d.joint(joint).qpos[0])/.33
 def render(self,renderer,angle=0):
  c=mj.MjvCamera();mj.mjv_defaultCamera(c)
  c.lookat[:]=[3.81,-1.05,.92];c.azimuth,c.elevation,c.distance=[(30,-26,2.1),(154,-25,1.85),(70,-49,1.48)][angle]
  opt=mj.MjvOption();opt.sitegroup[:]=0
  opt.geomgroup[:]=[0,1,0,0,0,0]
  renderer.update_scene(self.d,camera=c,scene_option=opt)
  return renderer.render()
if __name__=='__main__':
 from PIL import Image
 k=Kitchen();print(k.m.nu,k.m.nsensor,k.opening(),k.touch())
 with mj.Renderer(k.m,432,640) as renderer:
  for i in range(800):
   x=min(.37,i*.00065) if i<620 else .37-(i-620)*.001
   k.step(x)
   if i%100==0:print(i,k.opening(),k.d.joint('rail').qpos,list(k.touch())[:3])
   if i in (0,400,799):Image.fromarray(k.render(renderer)).save(f'/dev/shm/test{i}.jpg')
 print('end',k.opening())
