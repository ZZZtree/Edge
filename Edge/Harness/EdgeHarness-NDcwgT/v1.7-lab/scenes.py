import copy
import xml.etree.ElementTree as ET
import world
from world import seq,col
import numpy as np
from math import pi
# Name, destination group, shape, radius / half sizes, paint, accessory.
catalog={
 'red':('红色印章',0,'box',(.035,.025,.028),'e34b41'),
 'green':('绿色橡皮',0,'box',(.041,.024,.023),'34b98a'),
 'ink':('蓝色墨水瓶',0,'cylinder',(.026,.031),'2956a9'),
 'tape':('黄色胶带',0,'cylinder',(.029,.022),'f9ba26'),
 'can':('蓝色饮料罐',1,'cylinder',(.027,.038),'2378ee'),
 'purple':('紫色药瓶',1,'cylinder',(.025,.033),'925ad9'),
 'glass':('青色杯子',1,'cylinder',(.027,.034),'12a9b7'),
 'pack':('橙色包装盒',2,'box',(.038,.026,.032),'f3933a'),
 'black':('黑色电池',2,'box',(.031,.024,.029),'36465b'),
 'pink':('粉色便签',2,'box',(.034,.027,.021),'e986b8'),
 'wood':('棕色积木',2,'box',(.033,.025,.027),'a46232')}
order=['ink','pack','glass','green','can','black','red','purple','pink','tape','wood']
slots=[[(.272,-.024),(.409,-.024),(.272,-.121),(.409,-.121)],
 [(-.50,.145),(-.50,.004),(-.50,-.137)],
 [(-.271,-.282),(-.134,-.282),(.003,-.282),(.14,-.282)]]
names=['抽屉','左侧蓝盘','前侧绿盘']
def build(dual):
 root=ET.fromstring(world.xml())
 w=root.find('worldbody');a=root.find('actuator')
 for b in list(w.findall('body')):
  if b.get('name')!='base':w.remove(b)
 for g in list(w.findall('geom')):
  if g.get('name')=='desk':g.set('size','.615 .37 .014');g.set('rgba',col('e1e6ee'))
  elif g.get('type')=='box':
   z=float(g.get('pos').split()[2])
   if z>-.03 or z<-.7:w.remove(g)
   elif z>-.1:g.set('size','.616 .371 .032')
 def shape(p,k,pos,size,c,**kwargs):
  return ET.SubElement(p,'geom',type=k,pos=seq(pos),size=seq(size),rgba=col(c),**kwargs)
 def box(p,pos,sz,c,solid=False,**kw):
  if solid:kw.update(contype='8',conaffinity='6')
  return shape(p,'box',pos,sz,c,**kw)
 def cyl(p,pos,r,z,c):return shape(p,'cylinder',pos,(r,z),c)
 def mark(co,sz,c,bg):
  x,y=co;l,d=sz
  box(w,(x,y,.0003),(l,d,.0003),bg)
  for s in (-1,1):
   box(w,(x+s*l,y,.0008),(.002,d,.0005),c)
   box(w,(x,y+s*d,.0008),(l,.002,.0005),c)
 if dual:
  # Duplicate all actuated links. Home coordinates are relative to each shoulder.
  first=w.find('body');second=copy.deepcopy(first)
  for tag in second.iter():
   if tag.get('name'):tag.set('name','R_'+tag.get('name'))
   if tag.get('rgba')==col('385ef3'):tag.set('rgba',col('0da58f'))
  w.append(second)
  for tag in list(a):
   twin=copy.deepcopy(tag);twin.set('joint','R_'+tag.get('joint'));a.append(twin)
  first.set('pos','-.25 .279 .146');second.set('pos','.25 .279 .146')
  for g in list(w.findall('geom')):
   if g.get('type')=='cylinder':
    pos=list(map(float,g.get('pos').split()));pos[0]=-.25;g.set('pos',seq(pos))
    cp=copy.deepcopy(g);pos[0]=.25;cp.set('pos',seq(pos));w.append(cp)
  mark((0,-.199),(.323,.078),'4e76da','c3d5f3')
  mark((0,.077),(.323,.066),'119c80','a4e3cd')
  box(w,(0,-.057,.045),(.33,.009,.045),'394761',True,name='barrier')
  for i in range(-10,11):box(w,(i*.031,-.057,.091),(.009,.009,.001),'ffd461')
  beam=ET.SubElement(w,'body',name='beam',pos='0 -.199 .029')
  ET.SubElement(beam,'freejoint')
  box(beam,(0,0,0),(.293,.025,.028),'ed8131',mass='.216',contype='4',conaffinity='7',name='beam')
  box(beam,(.079,0,.043),(.045,.024,.015),'3e526b',mass='.075')
  box(beam,(.079,0,.058),(.031,.016,.001),'ffbf41')
  for x in [-.207,.207]:
   box(beam,(x,0,.028),(.05,.025,.0004),'273850')
   for s in [-1,1]:
    box(beam,(x,s*.025,0),(.05,.0005,.028),'273850')
    box(beam,(x+.046*s,0,.029),(.002,.025,.0007),'f0efe8')
  for s in [-1,1]:
   box(beam,(s*.291,0,0),(.005,.026,.029),'445370')
   for j in range(-3,4):box(beam,(j*.022,s*.025,0),(.004,.0005,.015),'c55c20')
  return ET.tostring(root,encoding='unicode')
 mark((-.5,0),(.066,.219),'416de2','c7d9fb')
 mark((-.065,-.282),(.275,.069),'07998b','b3e8d9')
 for x,y in slots[1]+slots[2]:
  for dx in (-.04,.04):
   box(w,(x+dx,y,.00085),(.001,.035,.0002),'f3faff')
 for i,k in enumerate(order):
  name,group,kind,size,paint=catalog[k]
  layout={'ink':(-.364,-.159),'pack':(-.225,-.116),'glass':(-.058,-.17),'green':(.089,-.105),'wood':(.089,-.105),
          'pink':(-.078,.018),'red':(-.078,.018),'purple':(.072,.064),'tape':(-.218,.023),'can':(-.367,-.009),'black':(-.303,.151)}
  x,y=layout[k];h=size[-1]+{'red':.0423,'green':.0543}.get(k,0)
  ob=ET.SubElement(w,'body',name=k,pos=seq((x,y,h+.0001)))
  ET.SubElement(ob,'freejoint')
  shape(ob,kind,(0,0,0),size,paint,mass='.069',name=k,contype='4',conaffinity='7')
  if kind=='cylinder':
   if k in ('ink','purple'):
    cyl(ob,(0,0,h+.005),.016,.005,'26354a' if k=='ink' else 'fafafa')
    cyl(ob,(0,0,-.006),size[0]+.0002,.009,'d7e7ff')
   elif k=='glass':
    cyl(ob,(0,0,h+.0004),.023,.0004,'006377')
    cyl(ob,(0,0,h+.0008),.020,.0002,'208b9d')
   elif k=='tape':
    cyl(ob,(0,0,h+.0004),.019,.0005,'f1ebd0')
    cyl(ob,(0,0,h+.001),.014,.0004,'775639')
   else:
    for sign in [-1,1]:cyl(ob,(0,0,sign*h),.027,.001,'adc0d3')
    cyl(ob,(0,0,0),.0272,.004,'d8ebff')
  elif k=='red':cyl(ob,(0,0,h+.005),.015,.005,'a1252a')
  elif k=='black':
   for sign in [-1,1]:cyl(ob,(sign*.016,0,h+.002),.006,.002,'e0ae4b')
  elif k=='wood':
   for i in [-1,0,1]:box(ob,(0,i*.012,h+.0002),(.022,.001,.0003),'76441c')
  else:
   box(ob,(0,0,h+.0003),(.008,size[1],.0004),'fff1d0')
   box(ob,(0,-size[1],0),(.008,.0005,h),'fff1d0')
 # Cabinet with a single passive prismatic joint, no motor or pose overrides.
 x=.341
 for side in [-1,1]:box(w,(x+side*.154,.193,.062),(.006,.142,.062),'667a99',True)
 box(w,(x,.328,.06),(.151,.006,.06),'455975',True)
 box(w,(x,.194,.12),(.161,.144,.006),'657fa4',True)
 box(w,(x,.191,.127),(.14,.121,.001),'8196b4')
 drawer=ET.SubElement(w,'body',name='drawer',pos=seq((x,.044,0)))
 ET.SubElement(drawer,'joint',name='rail',type='slide',axis='0 -1 0',range='0 .244',damping='2.2',frictionloss='.48',armature='.01')
 box(drawer,(0,.135,.008),(.144,.134,.005),'c1956a',True,mass='.32')
 for side in [-1,1]:box(drawer,(side*.141,.135,.033),(.003,.134,.023),'b38259',True,mass='.034')
 box(drawer,(0,.265,.036),(.144,.004,.03),'b38259',True,mass='.04')
 box(drawer,(0,0,.055),(.149,.006,.054),'a6bbd6',True,mass='.09')
 for side in [-1,1]:box(drawer,(side*.060,-.036,.076),(.006,.036,.009),'384d66',True,mass='.01')
 box(drawer,(0,-.072,.076),(.066,.013,.014),'233652',True,name='handle',mass='.058')
 return ET.tostring(root,encoding='unicode')
