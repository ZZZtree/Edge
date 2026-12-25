from world import *
import mujoco as mj

class Simulation:
 def __init__(self):
  self.m=mj.MjModel.from_xml_string(xml());self.d=mj.MjData(self.m)
  self.reset()
 def reset(self):
  mj.mj_resetData(self.m,self.d)
  self.target=HOME.copy();self.grip=0.;self.held=None;self.failed=False
  self.d.qpos[:6]=ik(HOME)
  self.d.qpos[6:21]=np.tile([-.16,0,0],5)
  self.d.ctrl[:]=self.d.qpos[:21]
  mj.mj_forward(self.m,self.d)
  for _ in range(80):self.step()
 def step(self):
  self.d.qfrc_applied[:6]=self.d.qfrc_bias[:6]
  mj.mj_step(self.m,self.d)
 def xyz(self,key):return self.d.body(key).xpos.copy()
 def contact(self,key):
  mask=0
  obj=self.m.geom(key).id
  for c in self.d.contact:
   if c.efc_address<0:continue
   g=c.geom2 if c.geom1==obj else c.geom1 if c.geom2==obj else -1
   if g>=0:
    name=self.m.body(self.m.geom_bodyid[g]).name
    if name.startswith('f') and name[1].isdigit():mask|=1<<int(name[1])
  return mask
 def move(self,point=None,grip=None,seconds=.5):
  src=self.target.copy();end=np.array(point if point is not None else src)
  g0=self.grip;g1=g0 if grip is None else grip
  n=int(seconds*500)
  ik(end)
  for i in range(n):
   f=(i+1)/n;u=f*f*(3-2*f)
   if i%3==0 or i==n-1:
    self.target=src+u*(end-src)
    if not getattr(self,"regulating",None):self.grip=g0+u*(g1-g0)
    self.d.ctrl[:6]=ik(self.target)
    s=self.grip
    self.d.ctrl[6:]=[-.16+.21*s,.30*s,.33*s]*5
   self.step()
   yield
 def go(self,x,y,z):
  yield from self.move((x,y,z),seconds=max(.42,np.linalg.norm(self.target-[x,y,z])*3.2))
 def wait(self,seconds):
  for _ in range(round(seconds*500)):self.step();yield
 def high(self):
  if self.target[2]<.254:yield from self.go(*self.target[:2],.258)
 def open(self):
  yield from self.move(grip=0.,seconds=.42)
  self.held=None
 def grasp(self,key):
  if self.held:raise ValueError('手中有物体，请先放下')
  x,y,z=self.xyz(key)
  if z<0 or abs(x)>.45 or not -.285<y<.155:raise ValueError('目标偏离可抓取区域，请重置')
  yield from self.high()
  yield from self.open()
  yield from self.go(x,y,.258)
  yield from self.go(x,y,self.down(key)+self.support(key,z))
  yield from self.wait(.14)
  yield from self.move(grip=1.,seconds=.35)
  yield from self.wait(.16)
  mask=self.contact(key)
  if not(mask&16 and mask&15):
   yield from self.open();yield from self.high()
   raise ValueError('未形成对指接触，请重试')
  self.held=key
  yield from self.high()
  yield from self.wait(.16)
  if self.xyz(key)[2]<.115 or not self.contact(key):
   self.held=None
   raise ValueError('物体滑落，请检查桌面')
 def down(self,key):
  return {'purple':.121,'blue':.105,'yellow':.098}.get(key,.1)
 def destination(self,key,zone):
  if zone=='origin':spots=[ITEMS[key][-2:]]
  elif zone=='center':spots=[(0,-.042),(0,-.005),(0,-.079)]
  elif zone in ('left','right'):
   spots=[(-.342 if zone=='left' else .342,y) for y in (-.065,-.192,.062)]
  else:raise ValueError('未知目标位置')
  for xy in spots:
   if all(k==key or np.linalg.norm(self.xyz(k)[:2]-xy)>.108 for k in ITEMS):return xy
  raise ValueError('目的地没有空位，请先腾出空间')
 def put(self,zone):
  key=self.held
  if not key:raise ValueError('还没有抓住物体')
  x,y=self.destination(key,zone)
  yield from self.high()
  yield from self.go(x,y,.258)
  yield from self.wait(.10)
  if self.xyz(key)[2]<.11:
   self.held=None;raise ValueError('搬运中物体滑落')
  yield from self.go(x,y,self.down(key)+.004)
  yield from self.wait(.10)
  yield from self.open()
  yield from self.wait(.12)
  yield from self.high()
  p=self.xyz(key)
  if np.linalg.norm(p[:2]-[x,y])>.069 or p[2]<.01:raise ValueError('未稳定放在预定位置')
 def home(self):
  yield from self.high();yield from self.go(*HOME)
if __name__=='__main__':
 for key in ITEMS:
  sim=Simulation()
  try:
   for _ in sim.grasp(key):pass
   for _ in sim.wait(1.):pass
   print('hold',key,sim.contact(key),sim.xyz(key),sim.xyz('palm'))
   for _ in sim.put('left'):pass
   print('placed',sim.xyz(key))
  except Exception as e:print(key,e,sim.xyz(key),sim.xyz('palm'),sim.contact(key))
