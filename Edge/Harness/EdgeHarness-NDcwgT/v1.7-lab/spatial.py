"""Symbolic skills shared by the original five-item scene and the clutter scene."""
import numpy as np
import side
from world import ITEMS,ZONES,ik
from scenes import catalog
from force import ForceArm

class Free(ForceArm):
 dual=False
 free=True
 def reset(self):
  self.layout=getattr(self,'layout',0)
  self.lift_mm=getattr(self,'lift_mm',102)
  self.side=None;self.payload=None;self.lifted=False;self.drift=0.;self.gaps=0;self.upper_hits=0
  self.phase='待机';self.done=set();self.focus=None;self.stacked=0
  super().reset()
  if self.layout:
   rng=np.random.default_rng(self.layout)
   offset=rng.uniform(-.018,.018,(len(ITEMS),2))
   for i,k in enumerate(ITEMS):
    j=self.m.jnt_qposadr[self.m.body(k).jntadr[0]]
    self.d.qpos[j:j+2]=np.asarray(ITEMS[k][-2:])+offset[i]
   for _ in range(80):self.step()
 def step(self):
  super().step()
  if not self.payload:return
  k=self.side;u=self.payload
  self.drift=max(self.drift,float(np.linalg.norm(self.xyz(k)[:2]-self.xyz(u)[:2])))
  self.gaps=0 if touches(self,k,u) else self.gaps+1
  self.upper_hits+=int(bool(self.contact(u)))
  if self.drift>.012 or self.gaps>12 or self.upper_hits>3:raise ValueError('上层移动、分离或被手指碰到')
 def support(self,key,z):return max(0,z-ITEMS[key][3])

def free(s):return getattr(s,'free',False)
def items(s):return ITEMS if free(s) else catalog
def half(s,k):return s.m.geom(k).size.copy()
def extent(s,k):
 v=half(s,k)
 if v[2]>0:return v
 if v[1]>0:return np.array([v[0],v[0],v[1]])
 return np.repeat(v[0],3)
def touches(s,a,b):
 ids={s.m.geom(a).id,s.m.geom(b).id}
 return any(c.efc_address>=0 and {c.geom1,c.geom2}==ids for c in s.d.contact)
def atop(s,k):
 for u in items(s):
  if u!=k and s.xyz(u)[2]>s.xyz(k)[2]+.008 and touches(s,k,u):return u
 return None
def snapshot(s):
 parts=[]
 for k,d in items(s).items():
  p=np.rint(s.xyz(k)*1000).astype(int)
  upper=atop(s,k)
  parts.append(f'{k}={d[0]}({p[0]},{p[1]},{p[2]})'+(f'上方有{upper}' if upper else ''))
 return '。手里拿着：'+(s.held or '无')+'。可用物品及中心坐标mm：'+'；'.join(parts)
def check_base(s,obj,base):
 if base==obj:raise ValueError('不能把物体放在自己上面')
 if base not in items(s):raise ValueError('需要一个支撑物')
 if half(s,base)[1]==0 or base in ['purple','ink','red'] and not free(s) or base=='purple':
  raise ValueError('支撑物没有可用的平整顶面')
 if s.d.body(base).xmat[-1]<.985:raise ValueError('目标倾斜，不能作为支撑')
 u=atop(s,base)
 if u and u!=obj:raise ValueError('目标上已有'+items(s)[u][0])
 if not free(s) and base in s.done:raise ValueError('目标已收纳，不能在收纳区堆叠')
 z=s.xyz(base)[2]+extent(s,base)[2]
 if z+s.down(obj)>.24:raise ValueError('超过当前抓手的安全放置高度')
def dest(s,k,b,op):
 p=s.xyz(b);a=extent(s,k);e=extent(s,b)
 if op=='on':
  check_base(s,k,b)
  return p[0],p[1],p[2]+e[2]
 dx,dy={'left_of':(-1,0),'right_of':(1,0),'front_of':(0,-1),'behind':(0,1)}[op]
 for sep in (.133,.156,.18):
  x,y=p[:2]+np.array([dx,dy])*sep
  if abs(x)>.434 or not -.28<y<.157 or np.hypot(x,y-.279)<.174:continue
  if not free(s) and x>.15:continue
  if all(u==k or np.linalg.norm(s.xyz(u)[:2]-[x,y])>.104 for u in items(s)):
   return x,y,0.
 raise ValueError('指定方向没有足够空间')
def relative(s,op,b):
 k=s.held
 if not k:raise ValueError('放置前需要先抓取物品')
 x,y,surface=dest(s,k,b,op)
 s.phase='对准支撑面' if op=='on' else '空间对位'
 yield from s.high()
 yield from s.go(x,y,.258)
 yield from s.wait(.16)
 if not s.contact(k):raise ValueError('抓取接触丢失')
 # Estimate the grasp transform again after transport. Align actual centroids.
 pos=s.xyz(k);palm=s.xyz('palm')
 ox,oy=pos[:2]-palm[:2]
 z=surface+extent(s,k)[2]+palm[2]-pos[2]+.002
 if not .092<=z<=.245:raise ValueError('无法保持有效指尖间隙')
 s.phase='缓慢下放'
 yield from s.go(x-ox,y-oy,z)
 yield from s.wait(.15)
 yield from s.open()
 yield from s.wait(.22)
 yield from s.high()
 s.phase='检查稳定性'
 for _ in range(25):
  yield from s.wait(.02)
  p=s.xyz(k)
  if op=='on':
   lower=s.xyz(b)
   if not touches(s,k,b) or max(abs(p[:2]-lower[:2]))>.018 or abs(p[2]-lower[2]-extent(s,b)[2]-extent(s,k)[2])>.006:
    raise ValueError('松手后堆叠不稳定')
  elif np.linalg.norm(p[:2]-[x,y])>.05:raise ValueError('放置位置偏移')
 s.stacked=int(op=='on')
def execute(s,step):
 op,key=step
 if s.held and getattr(s,'side',None) and op!='place':raise ValueError('侧夹持物时请先指定托盘或原位')
 if op=='side_pick' or (op=='pick' and free(s) and atop(s,key)):
  yield from side.pick(s,key)
 elif op in ('turn_cw','turn_ccw','tighten','soften'):
  yield from s.adjust(key,op)
 elif op=='pick':
  u=atop(s,key)
  if u:raise ValueError('请先移走上面的'+items(s)[u][0])
  s.phase='抓取并提升';s.focus=key
  yield from s.grasp(key);yield from s.wait(.35)
 elif op=='point':
  s.phase='悬停对位';yield from s.high();yield from s.go(*s.xyz(key)[:2],.224)
 elif op=='place':
  if getattr(s,'side',None):yield from side.put(s,key)
  else:s.phase='搬运放下';yield from s.put(key)
 elif op in ('spread','close_hand'):
  s.phase='张开手指' if op=='spread' else '合拢手指'
  yield from s.move(grip=0 if op=='spread' else 1.4)
 else:yield from relative(s,op,key)
