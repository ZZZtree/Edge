from pathlib import Path
import json,sys,xml.etree.ElementTree as E
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import marvin as v
from marvin import mj,np
joint='stack_4_main_group_2_slidejoint'
def build(task):
 a=E.parse(here/'kitchen.xml').getroot()
 for b in a.find('asset'):
  if b.get('file'):b.set('file',str(here/b.get('file')))
 a.find('compiler').attrib.update(balanceinertia='true',meshdir=str(v.BASE.parent.parent/'meshes'))
 a.findall('option')[-1].attrib.update(timestep='.001',integrator='implicit',iterations='50')
 E.SubElement(a.find('visual'),'global',offwidth='960',offheight='640')
 def attach(root,w,table,payload):
  base=E.SubElement(a.find('worldbody'),'body',name='marvin_rail',pos='3.86466 -1.69 .94',quat='.70710678 0 0 .70710678',childclass='marvin')
  E.SubElement(base,'inertial',pos='0 0 0',mass='5',diaginertia='.12 .12 .12')
  E.SubElement(base,'joint',type='slide',name='rail',axis='1 0 0',range='-.85 .85',damping='180')
  configure(a,base,task)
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
 def __init__(self,task):
  self.task=task
  self.m=m=build(task)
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
  if self.task in ("drawer","fridge"):d.joint(joint).qpos[:]=0
  if self.task in ("drawer","fridge"):d.joint("drawer_obj_joint0").qpos[1]+=.294755695
  self.target=np.zeros(56)
  self.target[self.arms]=self.path[0]
  self.target[self.ids['neck_2_joint']]=.38
  d.qpos[self.q]=self.target
  d.ctrl[:]=self.target
  mj.mj_forward(m,d)
 def step(self,x):
  d,m=self.d,self.m
  d.ctrl[:]=np.clip(self.target+d.qfrc_bias[self.f]/m.actuator_gainprm[:,0],*m.actuator_ctrlrange.T)
  for name,value in zip(("rail","side","up","yaw"),x):
   r=d.joint(name);kp,kd=(900,80) if name=="yaw" else (18000,1050)
   r.qfrc_applied[:]=r.qfrc_bias+np.clip(kp*(value-r.qpos)-kd*r.qvel,-220,220)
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
  if self.task=="box":c.lookat[:]=[3.23,-1.93,1.1]
  if self.task=="fridge":c.lookat[:]=[4.39,-1.2,1.22];c.distance=2.4;c.azimuth=[25,135,65][angle]
  opt=mj.MjvOption();opt.sitegroup[:]=0
  opt.geomgroup[:]=[0,1,0,0,0,0]
  renderer.update_scene(self.d,camera=c,scene_option=opt)
  return renderer.render()
fridge='fridge_main_group_fridge_door'
drawer='stack_4_main_group_2_door_main'
def configure(a,b,task):
 for name,axis,t in [('side','0 -1 0','slide'),('up','0 0 1','slide'),('yaw','0 0 1','hinge')]:
  E.SubElement(b,'joint',name=name,type=t,axis=axis,damping='40')
 world=a.find('worldbody')
 def box(body,pos,size,color,**kw):
  E.SubElement(body,'geom',type='box',pos=pos,size=size,rgba=color,group='1',friction='1.4 .005 .0001',solref='.004 1',**kw)
 if task=='box':
  b.set('pos','3.1 -2.344 1.14')
  box(world,'3.27 -1.75 .89','.57 .17 .015','.60 .37 .16 1')
  for x in (2.8,3.74):
   box(world,f'{x} -1.75 .445','.025 .22 .445','.24 .27 .28 1')
  obj=E.SubElement(world,'body',name='parcel',pos='3.1 -1.75 .9852')
  E.SubElement(obj,"inertial",mass=".16",pos="0 0 0",diaginertia=".00082 .00069 .00082")
  E.SubElement(obj,'freejoint',name='parcel_free')
  box(obj,'0 0 0','.08 .095 .08','.95 .28 .08 1',mass='.16')
  return
 if task=='push':return
 isdoor=task=='fridge'
 b.set('pos','4.2948 -1.603 1.289' if isdoor else '3.86466 -1.418 .94')
 door=world.find(".//body[@name='%s']"%(fridge if isdoor else drawer))
 x,y,z=(-.30986,-.589,.259) if isdoor else (0,-.224,0)
 box(door,f'{x} {y} {z}','.08 .095 .071','.12 .66 .67 1',mass='.055')
 box(door,f'{x} {y+.127} {z}','.021 .064 .018','.18 .32 .34 1',mass='.015')
