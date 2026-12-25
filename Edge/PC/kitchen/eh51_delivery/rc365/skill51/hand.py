import sys,json,copy,re,math
import xml.etree.ElementTree as E
from pathlib import Path
import numpy as np,mujoco as mj
out=Path('runs/20261220-skill51')
from spec51 import *
names=['pencil','lipstick','distr_counter_2','glue','can','milk']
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
 if c==2:
  kitchen=E.parse('rc365/kitchen.xml').getroot()
  obj=kitchen.find(".//body[@name='"+names[c]+"_main']")
  used=set()
  for g in obj.iter('geom'):
   if g.get('mesh'):used.add(g.get('mesh'))
   if g.get('material'):
    del g.attrib['material'];g.set('rgba',['.77 .26 .08 1','.15 .38 .84 1','.99 .92 .79 1'][c])
   if g.get('group')=='0':g.set('friction',g.get('friction','1 .005 .0001'))
  for el in kitchen.find('asset'):
   if el.get('name') in used:
    el.set('file',str((Path('rc365')/el.get('file')).resolve()));asset.append(el)
  w.append(obj)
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
def parse(text):
 vals=[{'伸':0,'半':30,'弯':60}[t] for t in re.findall('[伸半弯]',text)]
 return (*vals,int(re.search('对掌([0-9]+)',text)[1]),text.split()[-1])
def inputs():
 return [json.loads(line) for line in (out/'intent.jsonl').read_text().splitlines()]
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
def close(key,u):
 start=[0.,0.]
 if key[-1]=='四指先':start[0]=.4
 if key[-1]=='拇指先':start[1]=.4
 v=np.clip((u-np.repeat(start,[4,16]))/(1-max(start)),0,1)
 return vec(key)*v*v*(3-2*v)

