from yawhand import *
class Station:
 def __init__(self,m,c,wrist,shift=(0,0),yaw=0):
  self.m=m;self.c=c;d=self.d=init(m);self.b=b=m.body(names[c]+'_main').id
  obj=d.joint(m.body_jntadr[b])
  obj.qpos[:3]=[shift[0]*.001,shift[1]*.001,bottom[c]/1000+.0003]
  theta=np.deg2rad(yaw+(0 if c==6 else 90))/2
  obj.qpos[3:]=[np.cos(theta),0,0,np.sin(theta)]
  if c==6:
   tmp=obj.qpos[3:].copy();mj.mju_mulQuat(obj.qpos[3:],tmp,np.array([.5,-.5,-.5,-.5]))
  self.pos=np.array(wrist,dtype=float)*.001+[0,0,.12]
  self.cmd=np.zeros(20)
  if m.nmocap:
   d.mocap_quat[0]=[0,1,0,0] if c else [.70710678,-.70710678,0,0]
   d.mocap_pos[0]=self.pos
  else:d.qpos[:3]=self.pos
  mj.mj_forward(m,d)
  self.trace=[];self.desk=0;self.pen=0;self.z0=0
  self.move(100)
  self.z0=d.xpos[b,2];self.trace=[]
 def move(self,ms,delta=(0,0,0),cmd=None,turn=None):
  d,m=self.d,self.m
  if cmd is None:cmd=self.cmd
  dv=np.array(delta)*.001
  for n in range(5,ms+1,5):
   u=n/ms;s=u*u*(3-2*u);p=self.pos+dv*s
   if m.nmocap:d.mocap_pos[0]=p
   else:d.qfrc_applied[:3]=d.qfrc_bias[:3]+np.clip(18000*(p-d.qpos[:3])+190*(dv*6000*u*(1-u)/ms-d.qvel[:3]),-100,100)
   goal=getattr(self,'target',0.)
   if turn!=None:goal=turn*s
   d.qfrc_applied[3]=d.qfrc_bias[3]+np.clip(280*(goal-d.qpos[3])-7*d.qvel[3],-14,14)
   step(m,d,self.cmd+(cmd-self.cmd)*s)
   hits=set();desk=False;sides=[]
   for ct in d.contact:
    if ct.efc_address<0:continue
    a,b=m.geom_bodyid[ct.geom]
    if m.body_rootid[b]==self.b:a,b=b,a
    if m.body_rootid[a]==self.b and b:
     if hasattr(self,'peak'):
      sides.append((m.body(b).name.split('_')[1],float((ct.pos[0]-d.xpos[self.b,0])*1000),float((ct.pos[2]-d.xpos[self.b,2])*1000)))
     hits.add(m.body(b).name.split('_')[1])
    elif (not a or not b) and m.body_rootid[a]!=self.b:desk=True
    if hasattr(self,'peak'):
     k=(0 if b else 2) if m.body_rootid[a]==self.b else 1
     self.peak[k]=max(self.peak[k],float(-ct.dist*1000))
    self.pen=max(self.pen,-ct.dist*1000)
   if hasattr(self,'peak'):
    self.sides=sides
    if any(x*u<0 for h,x,z in sides if h=='tf' for j,u,v in sides if j in ('if','mf','rf','lf')):self.cross+=1
   self.desk+=int(desk)
   self.trace.append((round((d.xpos[self.b,2]-self.z0)*1000,2),sorted(hits)))
   if getattr(self,'video',None) is not None and (n%40==0 or n==ms or self.desk or self.peak[2]>=4):self.video.append((len(self.trace)*5,d.qpos.copy(),self.trace[-1][0]))
   if getattr(self,'branch',False):
    if self.desk or self.peak[2]>=4:
     self.stop='手碰桌' if self.desk else '物压桌'
     return
    if getattr(self,'cut',0)==n:return
  if turn!=None:self.target=turn
  self.pos=self.pos+dv;self.cmd=cmd

