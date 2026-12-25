import rig,random,math
from rig import E,np,mj
shapes=['长方形','正方形','三角形','圆形']
def layout(seed):
 r=random.Random(seed)
 return [r.sample(shapes,4) for _ in range(2)]
def poly(s):
 if s=='三角形':return np.array([[.112,.09],[-.112,.09],[0,-.152]])
 if s=='圆形':return np.array([[.085*math.cos(i*math.pi/12),.085*math.sin(i*math.pi/12)] for i in range(24)])
 x,y=(.08,.113) if s=='长方形' else (.08,.08)
 return np.array([[-x,-y],[x,-y],[x,y],[-x,y]])
def vec(p):return ' '.join(map(str,p))
def X(i):return -4+(i-3.5)*.45
def board(a,b,parts,slots):
 rig_base(a,b,'box')
 w=a.find('worldbody')
 w.remove(w.find("body[@name='parcel']"))
 for g in list(w.findall('geom')):
  if g.get('pos','').endswith((' .89',' .445')) and g.get('rgba') in ('.60 .37 .16 1','.24 .27 .28 1'):w.remove(g)
 b.set('pos', '-4 -.594 1.14')
 def box(parent,p,size,color,**kw):
  E.SubElement(parent,'geom',type='box',group='1',pos=vec(p),size=vec(size),rgba=color,friction='1.4 .005 .0001',solref='.004 1',**kw)
 box(w,[-4,0,.885],[1.9,.17,.02],'.18 .26 .32 1')
 E.SubElement(w,'light',pos='-4 0 3',dir='0 0 -1')
 for i,s in enumerate(parts):
  name='piece'+str(i)
  obj=E.SubElement(w,'body',name=name,pos=vec([X(i),0,0.9852]))
  E.SubElement(obj,'freejoint')
  E.SubElement(obj,'inertial',pos='0 0 0',mass='.16',diaginertia='.001 .001 .001')
  pts=[v for z in (-.08,.08) for x,y in poly(s) for v in (x,y,z)]
  E.SubElement(a.find('asset'),'mesh',name=name,vertex=vec(pts))
  E.SubElement(obj,'geom',type='mesh',mesh=name,friction='1.6 .005 .0001',solref='.004 1',rgba='1 .48 .08 1',group='1')
 for i,s in enumerate(slots):
  p=poly(s)
  for u,v in zip(p,np.roll(p,-1,axis=0)):
   x,y=v-u;L=np.linalg.norm(v-u)
   mid=(u+v)/2+np.array([y,-x])*(.052 if s=="圆形" else .039)/L
   box(w,[X(i+4)+mid[0],mid[1],.912],[L/2+.024,.006,.007],'.93 .89 .62 1',euler=vec([0,0,math.atan2(y,x)]))
rig_base=rig.configure
class OpenStation(rig.Kitchen):
 def __init__(self,seed):
  self.parts,self.slots=layout(seed)
  rig.configure=lambda a,b,t:board(a,b,self.parts,self.slots)
  try:super().__init__('sort')
  finally:rig.configure=rig_base
  self.state=[0,0,0,.36]
  for j,val in zip(('side','rail','up'),self.state[1:]):self.d.joint(j).qpos[:]=val
  for _ in range(100):self.step([0,0,.36,0])
 def pos(self,i):return self.d.body('piece'+str(i)).xpos.copy()
 def move(self,i,dest,draw=lambda:None):
  src=self.pos(i)
  if dest in 'ABCD':
   j='ABCD'.index(dest)
   if i==j:raise ValueError('目标是自身')
   target=self.pos(j)+[0,0,.16]
  else:
   j=int(dest)-1
   target=np.array([X((j+4)%8),0,.985])
  for m in range(4):
   if i==m:continue
   pt=self.pos(m)
   if np.linalg.norm(pt[:2]-src[:2])<.14 and pt[2]>src[2]+.1:raise ValueError('物体被压住')
   if np.linalg.norm(pt[:2]-target[:2])<.14 and pt[2]>target[2]-.1:raise ValueError('目标已占用')
  x=src[0]+4;y=target[0]+4
  sh=src[2]-.985;dh=target[2]-.985
  if max(sh,dh)>.5:raise ValueError('超出滑台范围')
  travel=max(.31,sh+.21,dh+.14)
  top=max(.36,travel)
  self.target_pos=target
  both=0
  self.fingers=[0,0]
  bias=.020 if self.parts[i] in ("三角形","长方形") else .039
  bias+=target[1]
  for n,h,s,r,z in [(int(300+190*abs(self.state[1]-x)),0,x,src[1],top),(320,0,x,src[1],sh),(355,20,x,src[1],sh),(315,42,x,src[1],travel),(int(460+210*abs(y-x)),42,y,bias,travel),(300,20,y,bias,dh+.019),(260,0,y,bias,dh+.018),(340,0,y,bias,top)]:
   start=np.array(self.state)
   for t in range(1,n+1):
    f=t/n;g=f*f*(3-2*f)
    k,side,rail,up=start*(1-g)+np.array([h,s,r,z])*g
    lo=min(int(k),41)
    self.target[self.arms]=self.path[lo]+(k-lo)*(self.path[lo+1]-self.path[lo])
    self.step([rail,side,up,0])
    if t%40==0:draw()
    if t%10==0:
     hits={b for pair in self.touch() if 'piece'+str(i) in pair for b in pair if b.startswith(('l_','r_'))}
     both+=len({b[0] for b in hits})==2
     if self.d.body('piece'+str(i)).xpos[2]>1.15:
      self.fingers[1]+=1
      self.fingers[0]+=len({b[0] for b in hits if '_arm_' not in b})==2
   self.state=[h,s,r,z]
   if __name__=='__main__':print(h,np.round([self.d.joint(u).qpos[0] for u in ('side','rail','up')],3),self.d.body('piece'+str(i)).xpos.round(3),list(self.touch())[:2])
   if h==42 and z==travel and self.d.body('piece'+str(i)).xpos[2]<src[2]+.12:raise RuntimeError('未抬起')
  start=self.pos(i)
  self.samples=[]
  for t in range(100):
   self.step([r,s,z,0])
   self.samples.append(self.verify(i,dest)[0])
  self.drift=float(np.linalg.norm(self.pos(i)-start))
  print('settle',sum(self.samples),self.drift,flush=True)
  draw()
  return both,self.fingers
 def check(self,i,j):
  body=self.d.body('piece'+str(i))
  off=body.xpos-[X(j+4),0,0.985]
  p=poly(self.slots[j])
  verts=np.array([[x,y,-.08] for x,y in poly(self.parts[i])])@body.xmat.reshape(3,3).T+off
  inside=True
  for a,b in zip(p,np.roll(p,-1,axis=0)):
   x,y=b-a
   if max((verts[:,:2]-a)@np.array([y,-x]))>(.0465 if self.slots[j]=="圆形" else .0335)*np.linalg.norm(b-a):inside=False
  return bool(inside and max(abs(verts[:,2]+.08))<.004 and np.linalg.norm(self.d.joint(self.m.body('piece'+str(i)).jntadr[0]).qvel)<.03 and not any('piece'+str(i) in p for p in self.touch())),off.round(4)
 def stable(self,i,dest):
  _,delta=self.verify(i,dest)
  return sum(self.samples)>=90 and self.drift<.002,delta
 def verify(self,i,dest):
  if dest in '1234':return self.check(i,int(dest)-1)
  delta=self.pos(i)-self.target_pos
  support=True
  if dest in 'ABCD':
   j='ABCD'.index(dest)
   delta=self.pos(i)-self.pos(j)-[0,0,.16]
   support=any({self.m.body(self.m.geom_bodyid[g]).name for g in c.geom}=={'piece'+str(i),'piece'+str(j)} for c in self.d.contact)
  speed=np.linalg.norm(self.d.joint(self.m.body('piece'+str(i)).jntadr[0]).qvel)
  return bool(support and np.linalg.norm(delta[:2])<.06 and abs(delta[2])<.006 and speed<.03 and not any('piece'+str(i) in pair for pair in self.touch())),delta
if __name__=='__main__':
 import sys
 from open_plan import plan
 k=OpenStation(int(sys.argv[1]))
 raw,ms=plan(sys.argv[2],k.parts,k.slots)
 print(k.parts,k.slots,raw,ms)
 for t in raw.split(','):
  if t=='STOP':break
  i='ABCD'.index(t[0])
  print(t,k.move(i,t[1]),k.stable(i,t[1]),[k.pos(m).round(3) for m in range(4)])
  if not k.stable(i,t[1])[0]:break
