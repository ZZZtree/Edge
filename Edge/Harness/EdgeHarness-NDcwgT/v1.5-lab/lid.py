"""Bench fixture and a detachable, passively threaded cap. SI units."""
from xml.etree import ElementTree as ET
import numpy as np
import mujoco as mj
import world
from world import seq,col
from force import ForceArm

CENTER=np.array([0.,-.075,.132])
TRAVEL=.006
RELEASE=np.deg2rad(120.)
HEIGHT=.020
def scene_xml():
 root=ET.fromstring(world.xml())
 w=root.find('worldbody')
 for ob in list(w.findall('body')):
  if ob.get('name') in world.ITEMS:w.remove(ob)
 def part(parent,kind,pos,size,color,**opts):
  return ET.SubElement(parent,'geom',type=kind,size=seq(size),pos=seq(pos),rgba=col(color),**opts)
 fixed=ET.SubElement(w,'body',name='fixture',pos='0 -.075 0')
 solid=dict(contype='1',conaffinity='6')
 part(fixed,'box',(0,0,.006),(.083,.067,.006),'25354d',**solid)
 for i in (-1,1):
  part(fixed,'box',(i*.05,0,.029),(.009,.041,.017),'657b97',**solid)
  for j in (-1,1):
   part(fixed,'cylinder',(i*.069,j*.05,.013),(.005,.002),'c1cad2')
 part(fixed,'cylinder',(0,0,.053),(.04,.041),'4c49b2',name='bottle',**solid)
 part(fixed,'cylinder',(0,0,.06),(.0404,.015),'dcdff7')
 part(fixed,'box',(0,-.0405,.06),(.014,.0006,.004),'6350de')
 part(fixed,'cylinder',(0,0,.095),(.034,.003),'6766ce',**solid)
 part(fixed,'cylinder',(0,0,.1047),(.023,.0067),'473899',**solid)
 for h in (.101,.105,.109):
  part(fixed,'cylinder',(0,0,h),(.024,.0008),'b6b3ff')
 part(fixed,'cylinder',(0,0,.11155),(.019,.00018),'201d53')
 cap=ET.SubElement(w,'body',name='lid',pos=seq(CENTER))
 ET.SubElement(cap,'freejoint')
 part(cap,'cylinder',(0,0,0),(.030,HEIGHT),'ef8e23',mass='.066',contype='4',conaffinity='7',name='lid',friction='1.25 .004 .0002')
 for i in range(36):
  a=np.pi*i/18
  part(cap,'box',(.03*np.cos(a),.03*np.sin(a),0),(.0005,.00065,.017),'ffd485' if i%9 else '8e4017',euler=seq((0,0,a)))
 part(cap,'cylinder',(0,0,.0201),(.025,.0002),'ffb84f')
 part(cap,'box',(0,-.012,.0204),(.003,.012,.0004),'622b1b')
 part(cap,'box',(0,-.030,0),(.003,.0008,.019),'622b1b')
 return ET.tostring(root,encoding='unicode')

class Lid(ForceArm):
 dual=False
 cap_mode=True
 def __init__(self):
  self.m=mj.MjModel.from_xml_string(scene_xml());self.d=mj.MjData(self.m)
  self.body=self.m.body('lid').id
  self.reset()
 def reset(self):
  self.setting=getattr(self,'setting',10)
  self.phase='待机';self.done=set();self.released=False;self.off=False
  self.angle=0.;self.height=0.;self.friction=.017;self.trace=[];self.torque=0.
  super().reset()
 def step(self):
  # The screw supplies passive guide forces only. No pose edits or grasp welds.
  b=self.d.body('lid');w=self.d.xfrc_applied[self.body];w[:]=0
  R=b.xmat.reshape(3,3)
  self.angle=float(np.arctan2(R[1,0],R[0,0]))
  self.height=b.xpos[2]-CENTER[2]
  if not self.released:
   v=self.d.qvel[-6:-3];omega=R@self.d.qvel[-3:]
   p=b.xpos-CENTER
   rise=max(0.,self.angle)*TRAVEL/RELEASE
   self.torque=-self.friction*np.tanh(omega[2]/.7)-.003*omega[2]-.5*min(self.angle,0)
   w[:3]=-2400*p-17*v
   w[2]+=2400*rise+.066*9.81
   w[3:]=1.6*np.cross(R[:,2],[0.,0.,1.])-.009*omega
   w[5]=self.torque
   if self.angle>=RELEASE and abs(self.height-TRAVEL)<.002 and np.linalg.norm(p[:2])<.004:
    self.released=True;w[:]=0;self.torque=0.
  super().step()
  if self.monitor and not self.released and abs(self.yaw-self.angle)>.27:
   raise ValueError('腕盖角差过大，停止旋转')
  if round(self.d.time*500)%5==0:
   self.trace.append((self.d.time,self.phase,self.goal,self.normal,*self.loads,np.rad2deg(self.angle),self.height*1000,self.torque,self.released))
 def grip_lid(self,force):
  if self.released:raise ValueError('瓶盖已经旋开')
  if not self.held:
   self.phase='对准瓶盖'
   yield from self.high();yield from self.go(0,-.075,.262)
   yield from self.go(0,-.075,.211)
   yield from self.wait(.15)
  self.phase='闭环夹持'
  yield from self.squeeze('lid',force)
  self.held='lid'
 def twist(self):
  if self.held!='lid' or self.released:raise ValueError('需要先夹稳未旋开的瓶盖')
  self.phase='逆时针旋松'
  yield from self.rotate(np.deg2rad(132),2.25,TRAVEL)
  yield from self.wait(.16)
  if not self.released:raise ValueError('瓶盖未脱离螺纹，可能打滑')
  self.phase='提盖验收'
  yield from self.go(0,-.075,.277)
  yield from self.wait(.35)
  if self.height<.048 or self.lost:raise ValueError('瓶盖未随手抬起')
  self.off=True
 def deposit(self,zone):
  if not self.off or not self.held:raise ValueError('瓶盖尚未取下')
  x=.342 if zone=='right' else -.342;y=-.065
  self.phase='移到托盘'
  yield from self.go(x,y,.277)
  yield from self.wait(.15)
  dz=self.xyz('palm')[2]-self.xyz('lid')[2]
  self.phase='放下瓶盖'
  yield from self.go(x,y,dz+HEIGHT+.004)
  yield from self.wait(.1)
  yield from self.open()
  yield from self.high()
  yield from self.wait(.5)
  p=self.xyz('lid')
  if np.linalg.norm(p[:2]-[x,y])>.04 or abs(p[2]-HEIGHT)>.002 or self.d.body('lid').xmat[-1]<.98:raise ValueError('瓶盖没有平稳落入托盘')
  self.done.add(zone)
 def state(self):
  status='已放下' if self.done else '已取下并握持' if self.off else '已夹住' if self.held else '尚未夹住'
  return f'力控旋盖。夹具固定紫瓶，橙色瓶盖{status}。当前夹持目标 {self.setting} N。左右托盘空闲。'
 def expand(self,plan):
  if self.done:raise ValueError('本轮瓶盖已放置，请重置场景')
  held=bool(self.held);off=self.off;out=[]
  for op,k in plan:
   if op in ('grip','unscrew'):
    if k!='lid' or off:raise ValueError('请选择仍在瓶身上的瓶盖')
    if op=='grip' or not held:out.append(('grip','lid'));held=True
    if op=='unscrew':out.append((op,k));off=True
   elif op=='place' and k in ('left','right') and off and held:
    out.append((op,k));held=False
   else:raise ValueError('需要先旋开瓶盖，再选择左托盘或右托盘')
  return out
 def describe(self,c):
  op,k=c
  if op=='grip':return f'夹稳瓶盖 · 目标 {self.setting} N'
  if op=='unscrew':return '逆时针旋开并提起瓶盖'
  return '把瓶盖放到'+('右' if k=='right' else '左')+'托盘'
 def run(self,c):
  op,k=c
  if op=='grip':yield from self.grip_lid(self.setting)
  elif op=='unscrew':yield from self.twist()
  elif op=='place':yield from self.deposit(k)
  else:raise ValueError('未定义的操作')
 def save(self):
  import csv,time
  from pathlib import Path
  root=Path('runs')/'force';root.mkdir(parents=True,exist_ok=True)
  path=root/(time.strftime('%Y%m%d-%H%M%S')+'-'+str(time.time_ns()%1000000)+'.csv')
  with path.open('w',newline='',encoding='utf8') as f:
   w=csv.writer(f)
   w.writerow('time_s phase target_N filtered_N f0_N f1_N f2_N f3_N thumb_N cap_deg delta_z_mm thread_Nm released'.split())
   w.writerows(self.trace)
  return path
