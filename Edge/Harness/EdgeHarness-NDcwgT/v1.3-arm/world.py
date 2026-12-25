"""Desktop manipulator model. All lengths are metres, Z up. No robot I/O."""
import math
import numpy as np
from xml.etree.ElementTree import Element,SubElement as node,tostring

ITEMS={
 'red':('红色方块','box','0.035 0.025 0.028',.028,'d83a39',-.15,-.147),
 'blue':('蓝色罐子','cylinder','0.027 0.038',.038,'2570db',0,-.167),
 'yellow':('黄色小球','sphere','0.029',.029,'ffbb18',.15,-.15),
 'green':('绿色长方体','box','0.043 0.024 0.023',.023,'19a77b',-.12,.024),
 'purple':('紫色瓶子','cylinder','0.025 0.033',.033,'8e59dc',.117,.025),
}
ZONES={'left':'左托盘','right':'右托盘','center':'桌子中间','origin':'原位'}
BASE=.279
HOME=np.array([0,.087,.268])
LINK=(.38,.35)
def ik(p):
 x,y,z=p
 dx=x;dy=y-BASE
 a=math.atan2(dy,dx)
 radius=math.hypot(dx,dy)
 dz=z+.108-.146
 l1,l2=LINK
 c=(radius*radius+dz*dz-l1*l1-l2*l2)/(2*l1*l2)
 if abs(c)>1.00001 or radius<.08:raise ValueError('目标超出可达范围')
 b=-math.acos(np.clip(c,-1,1))
 h=math.atan2(dz,radius)-math.atan2(l2*math.sin(b),l1+l2*math.cos(b))
 return [a,h,b,-h-b,-a,0.]
def seq(a):return ' '.join(map(str,a))
def col(hex):return seq([int(hex[i:i+2],16)/255 for i in (0,2,4)])+' 1'

def xml():
 root=Element('mujoco',model='EdgeHarness Arm')
 node(root,'compiler',angle='radian',inertiafromgeom='auto')
 node(root,'option',timestep='.002',integrator='implicitfast',cone='elliptic',impratio='8',iterations='40')
 vis=node(root,'visual')
 node(vis,'global',offwidth='1440',offheight='1080',fovy='38')
 node(vis,'quality',shadowsize='2048',offsamples='4')
 node(vis,'map',znear='.015',zfar='15',shadowscale='.83')
 node(vis,'headlight',ambient='.41 .43 .46',diffuse='.41 .4 .39',specular='.14 .14 .14')
 asset=node(root,'asset')
 node(asset,'texture',type='skybox',builtin='gradient',rgb1='.44 .53 .65',rgb2='.80 .84 .89',width='512',height='512')
 d=node(root,'default')
 node(d,'geom',friction='1.6 .009 .0005',condim='4',solref='.006 1',solimp='.94 .99 .001',contype='0',conaffinity='0',density='0')
 w=node(root,'worldbody')
 node(w,'light',pos='-.32 -.4 1.45',dir='.28 .3 -1',diffuse='.35 .35 .38',specular='.16 .16 .18',cutoff='45')
 node(w,'light',pos='.6 .36 .93',dir='-.35 -.3 -1',diffuse='.16 .16 .18',castshadow='false')
 a=node(root,'actuator')
 white='e3e9f1';dark='24324a';slate='536884';accent='385ef3';silver='9daec6'
 def geom(p,shape,pos,size,color,**kw):
  return node(p,'geom',type=shape,pos=seq(pos),size=seq(size),rgba=col(color),**kw)
 def box(p,pos,sz,c,**kw):return geom(p,'box',pos,sz,c,**kw)
 def cyl(p,pos,r,h,c,ax='z',**kw):
  return geom(p,'cylinder',pos,(r,h),c,euler={'z':'0 0 0','x':'0 1.570796 0','y':'1.570796 0 0'}[ax],**kw)
 def cap(p,start,end,r,c,**kw):
  return node(p,'geom',type='capsule',fromto=seq((*start,*end)),size=str(r),rgba=col(c),**kw)
 box(w,(0,0,-.77),(1.9,1.9,.01),'abb8cc')
 box(w,(0,0,-.058),(.531,.361,.032),dark)
 box(w,(0,0,-.014),(.53,.36,.014),'d7deea',name='desk',contype='1',conaffinity='6',friction='.74 .002 .0001')
 for side in [-1,1]:
  for yy in [-.3,.3]:box(w,(.48*side,yy,-.4),(.027,.027,.33),slate)
  x=.342*side;c='4974e8' if side==-1 else '159489'
  box(w,(x,-.065,.0005),(.093,.194,.0005),'b1c8f0' if side==-1 else 'a0dfd4')
  for y in [-.258,.128]:box(w,(x,y,.002),(.096,.003,.002),c)
  for u in [-.094,.094]:box(w,(x+u,-.065,.002),(.003,.194,.002),c)
  for y in [-.13,0]:box(w,(x,y,.0011),(.089,.0009,.0001),'e6eff6')
  for j in range(1 if side==-1 else 2):box(w,(x+j*.018,-.282,.00045),(.006,.009,.00045),c)
 for y in [-.313,.19]:
  for i in range(-20,21):box(w,(.024*i,y,.0003),(.0009,.007 if i%5==0 else .003,.0003),silver)
 for x in [-.065,.065]:
  for y in [-.05,.05]:
   box(w,(x,y-.046,.0003),(.01,.001,.0003),slate)
 cyl(w,(0,BASE,.019),.084,.019,dark)
 cyl(w,(0,BASE,.041),.073,.005,accent)
 def joint(p,name,pos,axis,i):
  b=node(p,'body',name=name,pos=seq(pos))
  node(b,'inertial',mass=str([.38,.56,.39,.21,.12,.1][i]),pos=seq((.17 if i in (1,2) else 0,0,0)),diaginertia='.003 .006 .006')
  node(b,'joint',name=name,type='hinge',axis=axis,armature='.055',damping='1')
  node(a,'position',joint=name,kp=str([2500,3000,2200,1100,650,540][i]),kv=str([68,76,56,23,15,13][i]))
  return b
 base=joint(w,'base',(0,BASE,.146),'0 0 1',0)
 cyl(base,(0,0,-.054),.064,.048,white)
 cyl(base,(0,0,-.012),.065,.009,dark)
 parent=base
 for j,(length,offset) in enumerate(zip(LINK,[0,LINK[0]])):
  b=joint(parent,['upper','fore'][j],(offset,0,0),'0 -1 0',j+1)
  r=.061-j*.008
  cyl(b,(0,0,0),r,.066-j*.005,dark,'y')
  for s in [-1,1]:
   cyl(b,(0,s*(.067-j*.005),0),r*.87,.005,white,'y')
   cyl(b,(0,s*(.073-j*.005),0),r*.59,.002,accent,'y')
   cyl(b,(0,s*(.076-j*.005),0),r*.29,.0017,dark,'y')
  cap(b,(.036,0,0),(length-.04,0,0),r*.78,white)
  cyl(b,(length*.76,0,0),r*.8,.007,slate,'x')
  for s in [-1,1]:box(b,(length*.445,s*r*.77,0),(length*.225,.002,.006),accent)
  parent=b
 wrist=joint(parent,'pitch',(.35,0,0),'0 -1 0',3)
 cyl(wrist,(0,0,0),.043,.048,dark,'y')
 for s in [-1,1]:cyl(wrist,(0,s*.048,0),.034,.003,white,'y')
 swivel=joint(wrist,'yaw',(0,0,0),'0 0 1',4)
 cyl(swivel,(0,0,-.05),.034,.021,white)
 cyl(swivel,(0,0,-.066),.035,.004,accent)
 cyl(swivel,(0,0,-.083),.026,.012,dark)
 palm=joint(swivel,'palm',(0,0,-.108),'1 0 0',5)
 box(palm,(0,0,0),(.043,.046,.011),dark,contype='2',conaffinity='5')
 box(palm,(0,0,.007),(.0435,.044,.008),white)
 box(palm,(0,0,-.01),(.037,.037,.004),dark)
 for i,x in enumerate([-.029,-.0095,.0095,.029,0]):
  # Four fingers face the viewer, the thumb opposes them.
  sign=-1 if i!=4 else 1
  parent=palm
  for j,length in enumerate([.031,.026,.022]):
   name=f'f{i}_{j}'
   pos=(x,sign*.044,-.006) if j==0 else (0,0,-prev)
   b=node(parent,'body',name=name,pos=seq(pos))
   node(b,'joint',name=name,type='hinge',axis=f'{-sign} 0 0',range='-.55 1.4',armature='.00008',damping='.012')
   k=5 if i==4 else 1
   node(a,'position',joint=name,kp=str(1.35*k),kv=str(.023*k**.5),forcerange=f'{-k*.24} {k*.24}')
   radius=.010 if i==4 else .0076
   cap(b,(0,0,0),(0,0,-length),radius,dark,mass='.016' if i==4 else '.009',contype='2',conaffinity='5')
   box(b,(0,sign*radius*.54,-length*.52),(radius*.97,radius*.68,length*.35),white)
   cyl(b,(0,0,0),radius*.67,radius*1.03,slate,'x')
   prev=length;parent=b
 for key,(_,shape,size,h,c,x,y) in ITEMS.items():
  ob=node(w,'body',name=key,pos=seq((x,y,h+.0001)))
  node(ob,'freejoint')
  node(ob,'geom',type=shape,size=size,rgba=col(c),name=key,mass='.069',contype='4',conaffinity='7',friction='.8 .002 .0001',condim='6' if key=='yellow' else '4')
  if key=='blue':
   for s in [-1,1]:cyl(ob,(0,0,s*.037),.0271,.0017,silver)
   cyl(ob,(0,0,.039),.022,.0004,slate)
   cyl(ob,(0,0,-.009),.0271,.004,'e4f0ff')
  if key=='purple':
   cyl(ob,(0,0,.038),.015,.007,'7343c9')
   cyl(ob,(0,0,.048),.017,.005,white)
   cyl(ob,(0,0,.002),.0252,.007,'e4d6ff')
  if key=='yellow':cyl(ob,(0,0,0),.0291,.002,'fff2a2')
  if key=='green':box(ob,(0,0,.023),(.004,.024,.0004),'afe8cf')
  if key=='red':box(ob,(0,0,.028),(.014,.012,.0004),'ef6e58')
 return tostring(root,encoding='unicode')
