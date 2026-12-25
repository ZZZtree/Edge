from motion.marvin import *
from robots.marvin.adapter import POSES
from pathlib import Path
import xml.etree.ElementTree as E
import json,time,copy
root=Path(__file__).parent
rows=list(map(json.loads,(root/'results/phase_run.jsonl').read_text(encoding='utf8').splitlines()))
sizes={1:(20,75),4:(66,120),3:(35,100),13:(36,88),0:(8,175),5:(70,150),6:(81,204),14:(30,50),16:(65,100),17:(15,100),20:(45,100),21:(25,100)}
T=np.array([.51,-.42,-.235])
def txt(v):return ' '.join(map(str,v))
def scene(i):
 def add(r):
  for side in 'lr':E.SubElement(r.find('contact'),'exclude',body1=side+'_arm_link0',body2=side+'_arm_link1')
  w=r.find('worldbody')
  if i==6:
   for el in E.parse(root/'assets/asset.xml').getroot():
    el.set('file',str(root/'assets'/el.get('file')));r.find('asset').append(el)
   b=E.parse(root/'assets/body.xml').getroot();b.set('name','object');w.append(b)
  else:
   b=E.SubElement(w,'body',name='object')
   E.SubElement(b,'joint',type='free',damping='.0005')
   x,h=np.array(sizes[i])/2000
   for rad,half,off,mass in ([(.018,.032,-.012,.88),(.009,.012,.032,.12)] if i==13 else [(x,h,0,1)]):
    geom=E.SubElement(b,'geom',type='cylinder',size=txt([rad,half]),pos=txt([off,0,0]),quat='.70710678 0 .70710678 0',mass=str(.00356223*mass),rgba='.92 .4 .1 1')
    if i==5:geom.set('type','box');geom.set('size',txt([rad,rad,half]))
  r.find('option').attrib.update(cone='elliptic',impratio='20')
  for j,(p,axes) in enumerate([([0,-.8,0],'1 0 0 0 0 1'),([.8,0,0],'0 1 0 0 0 1'),([0,0,.8],'1 0 0 0 1 0')]):
   E.SubElement(w,'camera',name='view'+str(j),pos=txt(T+[0,0,.09]+np.array(p)),xyaxes=axes,projection='orthographic',fovy='.42')
 return add
def fingers(k):
 key=POSES['side_grasp' if k=='A' else 'pinch'] if k else [0,0,0,0,0,45]
 return np.deg2rad([u for i,x in enumerate(key[:5]) for u in (key[5] if i==0 else 0,x,x,x)])
class Bench:
 def __init__(self,i,scene_builder=None):
  self.i=i;self.robot=Marvin(scene(i) if scene_builder is None else scene_builder);m=self.m=self.robot.m
  self.obj=m.body('object').id
  self.idx=m.jnt_qposadr[m.actuator_trnid[:,0]]
  self.bias=m.jnt_dofadr[m.actuator_trnid[:,0]]
  self.fi=np.where((self.idx>=34)&(self.idx<54))[0]
  self.arm=np.where((self.idx>=27)&(self.idx<34))[0]
  self.mask=m.body_rootid[m.geom_bodyid]==self.obj
  for j in self.robot.arm:
   u=m.actuator(m.joint(j).name).id
   m.actuator_gainprm[u,0]=400;m.actuator_biasprm[u,1:3]=[-400,-22]
   m.dof_armature[m.jnt_dofadr[j]]=.03
  self.rend=None
 def reset(self,r):
  g,up,yaw,x,y=r['pose'];i=self.i
  d=self.d=mj.MjData(self.m)
  d.qpos[27:34]=[-.1,-.13,-.1,-1.7,-.8,.2,0]
  self.start=d.qpos.copy();self.start[-7:-4]=[2.,2.,2.]
  a=np.deg2rad(yaw+(0 if up or i==6 else 90))/2
  q=np.array([np.cos(a),0.,0.,np.sin(a)])
  if up and i!=6:mj.mju_mulQuat(q,q.copy(),np.array([2**-.5,0,-2**-.5,0]))
  if not up and i==6:mj.mju_mulQuat(q,q.copy(),np.array([.5,-.5,-.5,-.5]))
  height=sizes[i][int(up)]/2 if i!=6 else (101.945 if up else 74.962)
  d.qpos[-7:-4]=T+np.array([x,y,height+.3])/1000;d.qpos[-4:]=q
  mj.mj_forward(self.m,d)
  for _ in range(150):self.step(d,self.start,np.zeros(20))
  self.origin=d.xpos[self.obj].copy()
 def step(self,d,q,f):
  m=self.m
  u=q[self.idx]+d.qfrc_bias[self.bias]/m.actuator_gainprm[:,0]
  u[self.arm]+=1.5*(q[self.idx[self.arm]]-d.qpos[self.idx[self.arm]])
  u[self.fi]=f+d.qfrc_bias[self.bias[self.fi]]/m.actuator_gainprm[self.fi,0]
  d.ctrl[:]=u
  mj.mj_step(m,d)
 def close(self):
  if self.rend:self.rend.close()
 def observe(self,d):
  if not self.rend:self.rend=mj.Renderer(self.m,height=280,width=360)
  rr=self.rend;cloud=[];counts=[];centers={};extents={}
  for j in range(3):
   rr.update_scene(d,camera='view'+str(j))
   rr.enable_segmentation_rendering();seg=rr.render();rr.disable_segmentation_rendering()
   rr.enable_depth_rendering();z=rr.render();rr.disable_depth_rendering()
   y,x=np.nonzero((seg[:,:,1]==mj.mjtObj.mjOBJ_GEOM)&self.mask[seg[:,:,0].clip(0,len(self.mask)-1)])
   counts.append(len(x))
   if len(x):
    if j<2:extents[j]=(np.ptp(x)+1)*1.5;centers[j]=T[j]+((x.max()+x.min())/2-179.5)*.0015
    c=d.camera('view'+str(j))
    cloud.append(np.c_[(x-179.5)*.0015,(139.5-y)*.0015,-z[y,x]]@c.xmat.reshape(3,3).T+c.xpos)
  if not cloud:return None
  pts=np.vstack(cloud)
  lo,hi=pts.min(0),pts.max(0)
  for j,x in centers.items():lo[j],hi[j]=x-(hi[j]-lo[j])/2,x+(hi[j]-lo[j])/2
  axis=np.linalg.eigh(np.cov(pts.T))[1][:,-1]
  for j,w in extents.items():lo[j]=centers[j]-w/2000;hi[j]=centers[j]+w/2000
  return dict(xyz=((lo+hi)/2).round(5).tolist(),size_mm=((hi-lo)*1000).round(1).tolist(),pixels=counts,axis=axis.round(3).tolist())
 def plan(self,k,obs,offset=0):
  side=k=='A';a=self.robot
  x,y,z=obs['xyz']
  goal=np.array([x-(.14 if side else .144),y-(.063 if side else .026),max(T[2]+.056,z-.007) if side else max(T[2]+.097,z+obs['size_mm'][2]/2000+.067)+offset])
  rot=np.array([2**-.5,-2**-.5,0.,0.]) if side else np.array([0.,1.,0.,0.])
  q=self.start.copy();q[27:34]=[-.3,-.05,.1,-1.75,0,.25,.15] if side else [-.1,-.1,-.15,-1.75,-1.6,.2,-.35]
  path=[self.start]
  for p in [goal+[0,0,.095],goal,goal+[0,0,.1],goal+[.1,0,.1]]:
   for point in ([p] if len(path)==1 else np.linspace(prev,p,11)[1:]):
    q=a.solve('r',(point,rot),q)
    if q is None:return 'IK_'+str(len(path))
    if a.check(a.path(path[-1],q)):return 'collision'
    path.append(q)
   prev=p
  return path
 def run(self,k,obs,preview,offset=0,extended=False):
  d=copy.copy(self.d);m=self.m
  path=self.plan(k,obs,offset)
  if isinstance(path,str):return dict(ok=False,why=path)
  f=fingers(None);g=fingers(k);hold=[];checks=[]
  def result(why):
   delta=(d.xpos[self.obj]-self.origin)*1000
   return dict(ok=why=='ok',why=why,delta=delta.round(2).tolist(),observations=checks)
  for phase,(begin,end,ticks,u,v) in enumerate([(0,1,950,np.zeros(20),f),(1,11,620,f,f),(11,11,600,f,g),(11,21,600,g,g),(21,31,650,g,g),(31,31,210,g,g)]):
   if phase==1 and extended:
    fresh=self.observe(d)
    if fresh:
     checks.append(fresh)
     shift=np.subtract(fresh['xyz'][:2],obs['xyz'][:2])
     if .001<=np.linalg.norm(shift)<=.012:
      adj=dict(obs);adj['xyz']=list(fresh['xyz'][:2])+[obs['xyz'][2]]
      candidate=self.plan(k,adj,offset)
      if not isinstance(candidate,str) and not self.robot.check(self.robot.path(path[1],candidate[2])):
       path[2:]=candidate[2:];checks.append(dict(correction_mm=(1000*shift).tolist()))
   for t in range(1,ticks+1):
    s=t/ticks;s=s*s*(3-2*s)
    h=begin+s*(end-begin);j=int(h);b=h-j
    q=path[j] if not b else path[j]*(1-b)+path[j+1]*b
    self.step(d,q,u+s*(v-u))
    if d.warning.number.any():raise RuntimeError('unstable physics')
    if t%5:continue
    touch=set()
    for pair in self.robot.contacts(d):
     if 'object' in pair:
      other=next((p for p in pair if p!='object'),'')
      if other.startswith('r_'):touch.add(other.split('_')[1])
     else:return result('contact:'+str(pair))
    dz=d.xpos[self.obj,2]-self.origin[2]
    grasp='tf' in touch and bool(touch & {'if','mf','rf','lf'})
    if phase==2 and t==ticks and not grasp:return result('miss:'+str(sorted(touch)))
    if phase==3 and t==ticks and preview and extended:
     checks.append(self.observe(d))
     return result('ok' if grasp and .09<=dz<=.11 else 'lift_full')
    if phase==3 and t==300 and preview and not extended:return result('ok' if grasp and .04<=dz<=.06 else 'lift')
    if phase==5:hold.append(grasp and .09<=dz<=.11)
   if phase in [2,3,5]:checks.append(self.observe(d))
  err=np.linalg.norm((d.xpos[self.obj]-self.origin)[:2]-[.1,0])
  return result('ok' if sum(hold)>=40 and err<=.015 else 'drift')

