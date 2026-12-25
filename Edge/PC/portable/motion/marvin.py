"""Marvin simulation only. SI units, wrist frame = arm_link7."""
import numpy as np
import mujoco as mj
from robots.marvin.adapter import MODEL

class Marvin:
 def __init__(self,scene=None):
  import xml.etree.ElementTree as ET
  root=ET.parse(MODEL).getroot()
  root.find('compiler').set('meshdir',str((MODEL.parent/'../meshes').resolve()))
  for inc in root.findall('include'):
   tree=ET.parse(MODEL.parent/inc.get('file')).getroot()
   root.remove(inc)
   for contact in tree.findall('contact'):
    for ex in contact.findall('exclude'):
     a,b=ex.get('body1'),ex.get('body2')
     if a[:2]!=b[:2] or ('arm_link' in a and 'arm_link' in b and abs(int(a[-1])-int(b[-1]))>1 and min(int(a[-1]),int(b[-1]))<5):
      contact.remove(ex)
   root.extend(tree)
  if scene:scene(root)
  m=self.m=mj.MjModel.from_xml_string(ET.tostring(root,encoding='unicode'))
  self.d=mj.MjData(m)
  self.home=self.d.qpos.copy()
  self.ids={s:np.array([m.joint(f'{s}_arm_joint{i}').id for i in range(1,8)]) for s in 'lr'}
  self.arm=np.concatenate(list(self.ids.values()))
  self.ignored={frozenset([s+'_arm_link0',s+'_arm_link1']) for s in 'lr'}
  self.names=[m.body(i).name for i in m.geom_bodyid]
  self.fk(self.home)
 def fk(self,q):
  self.d.qpos[:]=q
  mj.mj_fwdPosition(self.m,self.d)
 def pose(self,s):
  b=self.d.body(s+'_arm_link7')
  return b.xpos.copy(),b.xquat.copy()
 def contacts(self,d):
  bad=set()
  for a,b in d.contact.geom:
   pair=frozenset((self.names[a],self.names[b]))
   if pair not in self.ignored:bad.add(tuple(sorted(pair)))
  return sorted(bad)
 def solve(self,s,target,seed,steps=120):
  m,d=self.m,self.d
  j=self.ids[s];ix=m.jnt_qposadr[j];lo,hi=m.jnt_range[j].T
  q=seed.copy()
  pos,quat=target
  if np.linalg.norm(pos-d.xpos[m.body(s+'_arm_link1').id])>.625:return None
  jac=np.zeros((6,m.nv));rot=np.zeros(3)
  for _ in range(steps):
   self.fk(q);p,r=self.pose(s)
   mj.mju_subQuat(rot,quat,r)
   v=pos-p
   if np.linalg.norm(v)<.0002 and np.linalg.norm(rot)<.001:
    return None if self.contacts(d) else q
   mj.mj_jacBody(m,d,jac[:3],jac[3:],m.body(s+'_arm_link7').id)
   J=jac[:,m.jnt_dofadr[j]].copy()
   J[3:]*=.2
   err=np.r_[v,.2*d.body(s+'_arm_link7').xmat.reshape(3,3)@rot]
   dq=J.T@np.linalg.solve(J@J.T+1e-4*np.eye(6),err)
   q[ix]=np.clip(q[ix]+dq/max(1,np.max(abs(dq))/.09),lo,hi)
  return None
 def path(self,a,b):
  n=max(1,int(np.ceil(max(abs(b-a))/.006)))
  return np.linspace(a,b,n+1)
 def check(self,path):
  m=self.m
  for i,q in enumerate(path):
   limited=m.jnt_limited.astype(bool);v=q[m.jnt_qposadr[limited]]
   if not np.isfinite(v).all() or ((v<m.jnt_range[limited,0]-1e-7)|(v>m.jnt_range[limited,1]+1e-7)).any():return i,'joint limit'
   self.fk(q)
   hit=self.contacts(self.d)
   if hit:return i,hit
 def coordinate(self,left,right):
  # Independent out-and-back tasks. Keep the other arm parked if paths conflict.
  sync=left+right-self.home
  if not self.check(sync):return 'parallel',sync
  for a,b in [(left,right),(right,left)]:
   serial=np.vstack([a,b])
   if not self.check(serial):return 'serial',serial
  raise ValueError('no feasible schedule')

