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
 # A force-limited vertical lift with a horizontal slide and opposed jaws.
 for i in (-1,1):
  for j in (-1,1):
   part(fixed,'cylinder',(i*.069,j*.05,.013),(.005,.002),'c1cad2')
  part(fixed,'box',(i*.095,.09,.01),(.010,.128,.01),'425378')
  part(fixed,'box',(i*.095,.09,.021),(.004,.128,.001),'96aacc')
 stage=ET.SubElement(w,'body',name='stage',pos='0 -.075 0')
 ET.SubElement(stage,'joint',name='rail',type='slide',axis='0 1 0',damping='70')
 ET.SubElement(stage,'joint',name='lift',type='slide',axis='0 0 1',damping='70')
 part(stage,'box',(0,.070,.046),(.088,.009,.01),'475b88',mass='.3')
 for i in (-1,1):
  part(stage,'box',(i*.082,.032,.046),(.008,.040,.01),'475b88')
  jaw=ET.SubElement(stage,'body',name='jaw'+str(i),pos=seq((i*.05,0,.045)))
  ET.SubElement(jaw,'joint',name='push'+str(i),type='slide',axis=seq((i,0,0)),damping='24')
  part(jaw,'box',(0,0,0),(.01,.029,.019),'677ea6',mass='.080',name='pad'+str(i),friction='2 .01 .001',**solid)
  part(jaw,'box',(i*.015,0,0),(.009,.012,.009),'2f4168')
 bottle=ET.SubElement(w,'body',name='bottle',pos='0 -.075 0')
 ET.SubElement(bottle,'freejoint')
 part(bottle,'cylinder',(0,0,.053),(.04,.041),'4c49b2',name='bottle',mass='.135',contype='4',conaffinity='7')
 part(bottle,'cylinder',(0,0,.06),(.0404,.015),'dcdff7')
 part(bottle,'box',(0,-.0405,.06),(.014,.0006,.004),'6350de')
 part(bottle,'cylinder',(0,0,.095),(.034,.003),'6766ce',contype='4',conaffinity='7')
 part(bottle,'cylinder',(0,0,.1047),(.023,.0067),'473899',contype='4',conaffinity='7')
 for h in (.101,.105,.109):
  part(bottle,'cylinder',(0,0,h),(.024,.0008),'b6b3ff')
 part(bottle,'cylinder',(0,0,.11155),(.019,.00018),'201d53')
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
  self.rail=0.;self.lift=0.;self.jaw=-.003;self.checked=False;self.raised=0.
  self.setting=getattr(self,'setting',10)
  self.phase='待机';self.done=set();self.released=False;self.off=False
  self.angle=0.;self.height=0.;self.friction=.017;self.trace=[];self.torque=0.
  super().reset()
 def step(self):
  delta=np.array([self.rail,self.lift,self.jaw,self.jaw])-self.d.qpos[21:25]
  self.d.qfrc_applied[21:25]=np.clip(delta*[6200,6200,2600,2600],-24,24)+self.d.qfrc_bias[21:25]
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
 def pos(self):
  return self.xyz('bottle')+self.d.body('bottle').xmat.reshape(3,3)@np.array([0.,0.,.012])
 def contact_pair(self,a,b):
  ids={self.m.geom(a).id,self.m.geom(b).id}
  return any(c.efc_address>=0 and {c.geom1,c.geom2}==ids for c in self.d.contact)
 def shift(self,axis,to,t):
  begin=getattr(self,axis);n=int(t*500)
  for j in range(n):
   u=(j+1)/n
   setattr(self,axis,begin+(to-begin)*u*u*(3-2*u))
   self.step();yield
  yield from self.wait(.1)
 def lift_bottle(self):
  if not self.held or not self.off:raise ValueError('需要先取下瓶盖')
  self.phase='瓶盖移至等候位'
  yield from self.go(-.165,-.075,.27)
  self.phase='侧夹抬升瓶身'
  yield from self.shift('lift',.080,.85)
  self.raised=self.pos()[2]-.012
  if self.raised<.067:raise ValueError('瓶身未抬起')
  self.phase='瓶身后移让位'
  yield from self.shift('rail',.155,1.1)
  if self.pos()[1]<.065 or self.pos()[2]<.08:raise ValueError('夹具打滑')
 def insert(self):
  if self.pos()[1]<.065 or self.pos()[2]<.08:raise ValueError('瓶底空间不足')
  self.phase='对准瓶底原位'
  from predict import carry
  yield from carry(self,[0,-.075,.255],'lid',seconds=1.15)
  yield from self.wait(.14)
  dp=self.xyz('palm')-self.xyz('lid')
  self.phase='垫入瓶盖'
  yield from self.go(dp[0],-.075+dp[1],.012+HEIGHT+dp[2]+.002)
  yield from self.wait(.15);yield from self.open()
  yield from self.high();yield from self.go(-.19,-.075,.27)
  if np.linalg.norm(self.xyz('lid')-[0,-.075,.032])>.007:raise ValueError('瓶盖放偏')
 def lower(self):
  self.phase='瓶身回到盖上方'
  yield from self.shift('rail',0.,1.1)
  self.phase='缓降瓶身'
  yield from self.shift('lift',.040,.8)
  self.phase='夹具松开'
  yield from self.shift('jaw',.014,.48)
  self.phase='检验独立支撑'
  yield from self.wait(.45)
  for _ in range(50):
   yield from self.wait(.02)
   if not self.contact_pair('bottle','lid') or any(self.contact_pair('bottle','pad'+str(i)) for i in [-1,1]) or self.d.body('bottle').xmat[-1]<.99 or abs(self.pos()[2]-.052)>.003 or np.linalg.norm(self.pos()[:2]-self.xyz('lid')[:2])>.009:
    raise ValueError('松开夹具后瓶底未稳定落在盖上')
  self.done.add('under');self.checked=True
 def state(self):
  status='已放下' if self.done else '已取下并握持' if self.off else '已夹住' if self.held else '尚未夹住'
  return f'力控旋盖。升降夹具夹住紫瓶，橙色瓶盖{status}。当前夹持目标 {self.setting} N。左右托盘空闲。'
 def expand(self,plan):
  if self.done:raise ValueError('本轮瓶盖已放置，请重置场景')
  held=bool(self.held);off=self.off;out=[]
  for op,k in plan:
   if (op=='under' and k in ('bottle','lid')) or (op=='place' and k=='bottle'):
    if not off:
     if not held:out.append(('grip','lid'))
     out.append(('unscrew','lid'));held=True;off=True
    if not held:raise ValueError('请先取回手中的瓶盖')
    out.extend([('lift','bottle'),('insert','lid'),('lower','bottle')]);held=False
   elif op in ('grip','unscrew'):
    if k!='lid' or off:raise ValueError('请选择仍在瓶身上的瓶盖')
    if op=='grip' or not held:out.append(('grip','lid'));held=True
    if op=='unscrew':out.append((op,k));off=True
   elif op=='place' and k in ('left','right') and off and held:
    out.append((op,k));held=False
   else:raise ValueError('需要先旋开瓶盖，再选择左托盘或右托盘')
  return out
 def describe(self,c):
  op,k=c
  if op=='lift':return '抬起瓶身并后移让位'
  if op=='insert':return '预测搬运轨迹，垫入瓶盖'
  if op=='lower':return '放回瓶身，松夹验收'
  if op=='grip':return f'夹稳瓶盖 · 目标 {self.setting} N'
  if op=='unscrew':return '逆时针旋开并提起瓶盖'
  return '把瓶盖放到'+('右' if k=='right' else '左')+'托盘'
 def run(self,c):
  op,k=c
  if op=='lift':yield from self.lift_bottle()
  elif op=='insert':yield from self.insert()
  elif op=='lower':yield from self.lower()
  elif op=='grip':yield from self.grip_lid(self.setting)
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
