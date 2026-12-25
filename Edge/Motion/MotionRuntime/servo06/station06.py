from hand import *
class Station:
 def __init__(self,m,c,wrist,shift=(0,0)):
  self.m=m;self.c=c;d=self.d=init(m);self.b=b=m.body(names[c]+'_main').id
  obj=d.joint(m.body_jntadr[b])
  obj.qpos[:3]=[shift[0]*.001,shift[1]*.001,(.01566 if c==2 else width[c]/2000)+.0003]
  obj.qpos[3:]=[.70710678,0,0,.70710678] if c!=None else [1,0,0,0]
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
 def move(self,ms,delta=(0,0,0),cmd=None):
  d,m=self.d,self.m
  if cmd is None:cmd=self.cmd
  dv=np.array(delta)*.001
  for n in range(5,ms+1,5):
   u=n/ms;s=u*u*(3-2*u);p=self.pos+dv*s
   if m.nmocap:d.mocap_pos[0]=p
   else:d.qfrc_applied[:3]=d.qfrc_bias[:3]+np.clip(18000*(p-d.qpos[:3])+190*(dv*6000*u*(1-u)/ms-d.qvel[:3]),-100,100)
   step(m,d,self.cmd+(cmd-self.cmd)*s)
   hits=set();desk=False;sides=[];pressure=0.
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
     if k==2:pressure=max(pressure,float(-ct.dist*1000))
     self.peak[k]=max(self.peak[k],float(-ct.dist*1000))
    self.pen=max(self.pen,-ct.dist*1000)
   if hasattr(self,'peak'):
    self.sides=sides
    if any(x*u<0 for h,x,z in sides if h=='tf' for j,u,v in sides if j in ('if','mf','rf','lf')):self.cross+=1
   self.desk+=int(desk)
   self.trace.append((round((d.xpos[self.b,2]-self.z0)*1000,2),sorted(hits)))
   if getattr(self,'guard',False):
    self.pressure=pressure
    if self.desk or self.peak[2]>=4:
     self.failed='手碰桌' if self.desk else '物压桌'
     self.pos=p;self.cmd=self.cmd+(cmd-self.cmd)*s;return
    if getattr(self,'monitor',False) and (n in [150,200,250,300,400,500] or (pressure>=2.4 and not self.warned)):
     if pressure>=2.4:self.warned=True
     change=self.check(n)
     if change is None:
      self.failed='暂停';self.pos=p;self.cmd=self.cmd+(cmd-self.cmd)*s;return
     if change:
      prev=self.cmd;self.cmd=prev+(cmd-prev)*s
      self.monitor=False;self.move(120,change);self.monitor=True
      if self.failed:return
      self.cmd=prev
  self.pos=self.pos+dv;self.cmd=cmd

