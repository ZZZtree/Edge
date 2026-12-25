import sys,json,copy,re,math
import xml.etree.ElementTree as E
from pathlib import Path
import numpy as np,mujoco as mj
out=Path('runs/20261220-skill51')
from spec51 import *
names=['pencil','lipstick','distr_counter_2','glue','can','milk']
names+=['distr_counter_1','drawer_obj','cube','lime','soap','capsule','wedge','vial','cork','nut']
items+=['糖浆瓶','铝箔盒','方块','青柠','香皂','胶囊棒','三角柱','细颈瓶','软木塞','六角柱']
width.extend([81,56,32,44,36,28,40,36,30,32])
length.extend([204,342,32,44,70,76,60,88,50,58])
bottom=[v/2 for v in width];bottom[6]=74.962;bottom[7]=27.969;bottom[2]=15.66;bottom[10]=12
def build(c=None,dynamic=True):
 root=E.parse('model/Mujoco/fixture_marvin_5dof_021pro_sim.xml').getroot()
 root.find('compiler').set('meshdir',str(Path('model/meshes').resolve()))
 for el in list(root):
  if el.tag not in ['compiler','option','default','asset','actuator','worldbody','visual']:root.remove(el)
 root.find('compiler').set('inertiagrouprange','0 0')
 root.find('option').attrib.update(cone='elliptic',impratio='20')
 w=root.find('worldbody');p=w.find(".//body[@name='r_arm_link7']")
 w.clear();w.append(p)
 p.attrib.update(mocap='true',pos='0 0 .4',quat='1 0 0 0')
 p.remove(p.find('joint'))
 if dynamic:
  p.attrib.update(mocap='false',pos='0 0 0',quat='0 1 0 0' if c is not None else '.70710678 -.70710678 0 0')
  for axis in (['1 0 0','0 -1 0','0 0 -1'] if c is not None else ['1 0 0','0 0 1','0 -1 0']):
   E.SubElement(p,'joint',type='slide',axis=axis,damping='0.1')
 E.SubElement(p,'joint',type='hinge',name='pivot',axis='0 0 -1',pos='.14 -.022 0',armature='.05',damping='.15')
 for g in p.iter('geom'):
  if g.get('group')!='1':g.set('group','3')
 for a in list(root.find('actuator')):
  if not re.match(r'r_[timrl]f_',a.get('joint','')):root.find('actuator').remove(a)
 # Preserve source self collision exclusions for hand links.
 contact=E.SubElement(root,'contact')
 bs={e.get('name') for e in p.iter('body')}
 for a in E.parse('model/Mujoco/contact.xml').iter('exclude'):
  if {a.get('body1'),a.get('body2')}<=bs:contact.append(a)
 asset=root.find('asset');used={g.get('mesh') for g in p.iter('geom')}
 for el in list(asset):
  if el.tag!='mesh' or el.get('name') not in used:asset.remove(el)
 E.SubElement(asset,'texture',type='skybox',builtin='gradient',rgb1='.21 .29 .39',rgb2='.83 .90 .98',width='256',height='1536')
 root.find('visual/headlight').attrib.update(diffuse='.65 .65 .65',ambient='.5 .5 .5')
 if c in (2,6,7):
  kitchen=E.parse('rc365/kitchen.xml').getroot()
  obj=kitchen.find(".//body[@name='"+names[c]+"_main']")
  used=set()
  for g in obj.iter('geom'):
   if g.get('mesh'):used.add(g.get('mesh'))
   if g.get('material'):
    del g.attrib['material'];g.set('rgba',{2:'.99 .92 .79 1',6:'.79 .31 .07 1',7:'.53 .78 .96 1'}[c])
   if g.get('group')=='0':g.set('friction',g.get('friction','1 .005 .0001'))
  for el in kitchen.find('asset'):
   if el.get('name') in used:
    el.set('file',str((Path('rc365')/el.get('file')).resolve()));asset.append(el)
  w.append(obj)
 elif c!=None and c>=8:
  obj=E.SubElement(w,'body',name=names[c]+'_main')
  E.SubElement(obj,'joint',type='free',damping='.0005')
  def geom(typ,size,col,mass=1,**kw):
   E.SubElement(obj,'geom',type=typ,size=size,rgba=col+' 1',group='0',friction='1 .005 .0001',mass=str(.00356223*mass),**kw)
  q='.70710678 0 .70710678 0'
  if c==8:geom('box','.016 .016 .016','.95 .34 .11')
  if c==9:geom('sphere','.022','.48 .82 .19')
  if c==10:geom('box','.035 .018 .012','.26 .8 .79')
  if c==11:geom('capsule','.014 .024','.96 .54 .09',quat=q)
  if c==13:
   geom('cylinder','.018 .032','.24 .54 .88',.88,quat=q,pos='-.012 0 0')
   geom('cylinder','.009 .012','.92 .88 .58',.12,quat=q,pos='.032 0 0')
  if c==14:geom('cylinder','.015 .025','.77 .51 .29',quat=q)
  if c in [12,15]:
   poly=[(-.020,-.020),(.020,-.020),(0,.020)] if c==12 else [(.016*math.cos(i*math.pi/3),.016*math.sin(i*math.pi/3)) for i in range(6)]
   if c==15:bottom[c]=16*math.sin(math.pi/3)
   verts=' '.join(f'{s*length[c]/2000} {y} {z}' for s in [-1,1] for y,z in poly)
   E.SubElement(asset,'mesh',name='solid',vertex=verts)
   geom('mesh','1','.86 .28 .43' if c==12 else '.62 .54 .92',mesh='solid')
 elif c!=None:
  obj=E.SubElement(w,'body',name=names[c]+'_main')
  E.SubElement(obj,'joint',type='free',damping='.0005')
  r=width[c]/2000;h=length[c]/2000
  attrs=dict(type='box',size=f'{h} {r} {r}') if c==5 else dict(type='cylinder',size=f'{r} {h}',quat='.70710678 0 .70710678 0')
  E.SubElement(obj,'geom',**attrs,group='0',mass='.00356223',friction='1 .005 .0001',rgba=['1 .75 .08 1','.9 .15 .31 1','','.3 .82 .6 1','.12 .62 .9 1','.9 .94 .98 1'][c])
 if c!=None:
  E.SubElement(w,'geom',name='desk',type='box',size='.5 .5 .015',pos='0 0 -.015',rgba='.54 .61 .68 1',group='1',friction='1 .005 .0001')
 m=mj.MjModel.from_xml_string(E.tostring(root,encoding='unicode'))
 assert m.nu==20
 return m
def vec(key):
 return np.deg2rad([u for i,x in enumerate(key[:5]) for u in (key[5] if i==0 else 0,x,x,x)])
def init(m):
 d=mj.MjData(m);mj.mj_forward(m,d)
 return d
def step(m,d,v,n=5):
 d.ctrl[:]=np.clip(v+d.qfrc_bias[m.jnt_dofadr[m.actuator_trnid[:,0]]]/m.actuator_gainprm[:,0],*m.actuator_ctrlrange.T)
 mj.mj_step(m,d,nstep=n)
 if np.any(d.warning.number):raise RuntimeError('physics warning')
def tip(m,d,j):
 body=m.jnt_bodyid[m.actuator_trnid[4*j+3,0]]
 gs=[i for i in np.where(m.geom_bodyid==body)[0] if m.geom_contype[i]]
 return max(gs,key=lambda i:np.linalg.norm(d.geom_xpos[i]-d.xpos[body]))

