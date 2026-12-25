from sim import *
from scenes import build,catalog,slots,names
def drain(gen):
 for _ in gen:pass
def smooth(t):return t*t*(3-2*t)
def opposing(mask):return bool(mask&16 and mask&15)
class Lab(Simulation):
 def __init__(self,dual=False):
  self.dual=dual;self.m=mj.MjModel.from_xml_string(build(dual));self.d=mj.MjData(self.m)
  self.reset()
 def reset(self):
  self.focus=None;self.done=set();self.phase='等待指令';self.contacts=[0,0]
  self.peaks={};self.lifts=0;self.tilt=0;self.live=False;self.bad=0;self.bumps=0;self.together=0
  if not self.dual:super().reset()
  else:mj.mj_resetData(self.m,self.d);self.held=None;self.failed=False
  if self.dual:
   self.pose=np.array([[.043,-.199,.257],[-.043,-.199,.257]])
   self.grips=np.zeros(2)
   for i,p in enumerate(self.pose):
    a=i*21;self.d.qpos[a:a+6]=ik(p);self.d.qpos[a+6:a+21]=[-.16,0,0]*5
   self.d.ctrl[:]=self.d.qpos[:42]
   mj.mj_forward(self.m,self.d)
   drain(self.wait(.35))
 def step(self):
  self.d.qfrc_applied[:6]=self.d.qfrc_bias[:6]
  if self.dual:self.d.qfrc_applied[21:27]=self.d.qfrc_bias[21:27]
  mj.mj_step(self.m,self.d)
  if self.dual and self.live:
   self.tilt=max(self.tilt,abs(math.degrees(math.asin(np.clip(self.d.body('beam').xmat[6],-1,1)))))
   self.lifts=max(self.lifts,self.xyz('beam')[2]-.028)
   if self.m.geom('barrier').id in self.d.contact.geom:self.bumps+=1
   if self.xyz('beam')[2]>.09:
    l,r=self.masks('beam')
    if opposing(l) and opposing(r):self.together+=1
    else:self.bad+=1
 def masks(self,key):
  mask=[0,0];oid=self.m.geom(key).id
  for c in self.d.contact:
   if c.efc_address<0:continue
   g=c.geom2 if c.geom1==oid else c.geom1 if c.geom2==oid else -1
   if g>=0:
    name=self.m.body(self.m.geom_bodyid[g]).name
    i=int(name.startswith('R_'));n=name[2:] if i else name
    if n.startswith('f') and n[1].isdigit():mask[i]|=1<<int(n[1])
  return mask
 def contact(self,key):return self.masks(key)[0]
 def support(self,key,z):return max(0.,z-catalog[key][3][-1])
 def down(self,key):return {'can':.105,'purple':.116,'ink':.114,'glass':.106}.get(key,.100)
 def rail(self):return self.d.joint('rail').qpos[0]
 def drawer(self,opening):
  self.focus='handle';self.phase='拉开抽屉' if opening else '合上抽屉'
  pos=self.rail()
  if opening and pos>.218 or not opening and pos<.014:return
  if not opening and any(.186<self.xyz(k)[0]<.504 and self.xyz(k)[2]>.084 for k in catalog):
   raise ValueError('抽屉中有物体过高，停止关合')
  y=-.028-pos
  yield from self.high();yield from self.open()
  yield from self.go(.341,y,.258)
  yield from self.go(.341,y,.141)
  yield from self.wait(.14)
  yield from self.move(grip=1.42,seconds=.36)
  yield from self.wait(.12)
  if not self.contact('handle'):raise ValueError('未扣住把手')
  yield from self.move((.341,-.285 if opening else -.015,.141),seconds=1.18)
  yield from self.wait(.14)
  yield from self.open()
  yield from self.high()
  if (self.rail()<.219 if opening else self.rail()>.013):raise ValueError(f'抽屉未到位 {self.rail():.3f}')
 def tidy(self,key):
  self.focus=key
  name,group,*_=catalog[key]
  if key in self.done:return
  if group==0 and self.rail()<.219:yield from self.drawer(True)
  self.focus=key;self.phase='抓取'+name
  dest=slots[group][sum(catalog[k][1]==group for k in self.done)]
  x,y=dest
  yield from self.grasp(key)
  self.phase='收纳至'+names[group]
  yield from self.go(x,y,.258)
  yield from self.wait(.1)
  if self.xyz(key)[2]<.112:raise ValueError('搬运中滑落 '+key)
  yield from self.go(x,y,self.down(key)+(.017 if group==0 else .004))
  yield from self.wait(.15);yield from self.open();yield from self.wait(.12);yield from self.high()
  p=self.xyz(key)
  if np.linalg.norm(p[:2]-dest)>.05 or not .014<p[2]<.067:raise ValueError('落点超出容差 '+key)
  self.done.add(key)
 def valid(self,k):
  x,y,z=self.xyz(k);g=catalog[k][1]
  if not .014<z<.073:return False
  if g==0:return .20<x<.482 and .045<y+self.rail()<.31 and z>.031
  if g==1:return -.566<x<-.434 and -.22<y<.22
  return -.34<x<.21 and -.351<y<-.213
 def both(self,y,z,grip,seconds,offset=0):
  src=self.pose.copy();a=self.grips.copy();n=round(seconds*500)
  for step in range(n):
   if step%3==0 or step==n-1:
    for i in range(2):
     u=smooth(min(1,max(0,(step+1-offset*i)/(n-offset*i))))
     point=src[i]+u*(np.array([.043 if i==0 else -.043,y,z])-src[i])
     self.pose[i]=point;v=self.grips[i]=a[i]+(grip-a[i])*u
     self.d.ctrl[i*21:i*21+6]=ik(point)
     self.d.ctrl[i*21+6:i*21+21]=[-.16+.21*v,.30*v,.33*v]*5
   self.step();yield
 def carry(self,back=False):
  self.focus='beam';self.phase='两端对位'
  y=self.xyz('beam')[1];end=-.199 if back else .077
  self.bad=0;self.bumps=0;self.tilt=0;self.lifts=0;self.together=0
  yield from self.both(y,.258,0,.64)
  yield from self.both(y,.10,0,.78)
  self.phase='双手合拢'
  yield from self.wait(.15);yield from self.both(y,.10,1,.4);yield from self.wait(.2)
  if not all(map(opposing,self.masks('beam'))):raise ValueError('未形成双侧稳定接触')
  self.live=True;self.phase='同步提升'
  yield from self.both(y,.27,1,.87)
  yield from self.wait(.35)
  if self.xyz('beam')[2]<.155:raise ValueError('提升高度不足')
  self.phase='协同跨越挡板'
  yield from self.both(end,.27,1,1.34)
  yield from self.wait(.25)
  self.phase='同步下放'
  yield from self.both(end,.103,1,1.02)
  self.live=False
  yield from self.wait(.2);yield from self.both(end,.103,0,.4)
  yield from self.wait(.17);yield from self.both(end,.257,0,.71)
  x,y,z=self.xyz('beam')
  if abs(y-end)>.035 or abs(x)>.025 or abs(z-.028)>.01 or self.bumps or self.together<400 or self.tilt>8:
   raise ValueError('协作未达标，请检查两侧接触与落点')
  self.done.add('back' if back else 'out')
 def command(self,c):
  if c=='open':yield from self.drawer(True)
  elif c=='shut':yield from self.drawer(False)
  elif c=='out' or c=='back':yield from self.carry(c=='back')
  elif c=='home':self.phase='返回待机位';yield from self.home()
  elif c in catalog:yield from self.tidy(c)
  else:raise ValueError('未知动作')
  yield from self.wait(.15)
  if not self.dual:
   for k in self.done:
    if not self.valid(k):raise ValueError('物品位置改变 '+k)
 def stats(self):
  if self.dual:return f'{self.xyz("beam")} tilt={self.tilt:.3f} contact={self.together} bad={self.bad} hit={self.bumps}'
  return f'{self.rail():.4f} '+str(self.xyz(self.focus) if self.focus and self.focus!='handle' else self.contact('handle'))
full=['open','red','green','ink','tape','shut','can','purple','glass','pack','black','pink','wood','home']
if __name__=='__main__':
 for dual,plan in [(True,['out','back']),(False,full)]:
  q=Lab(dual)
  for cmd in plan:
   try:drain(q.command(cmd));print(cmd,'OK',round(q.d.time,2),q.stats(),flush=True)
   except Exception as e:print(cmd,'FAIL',e,q.stats(),q.xyz('palm'),q.contact(q.focus));break
