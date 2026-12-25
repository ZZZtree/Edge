"""Lateral access to the lower layer of a stack."""
import numpy as np
from world import ITEMS
from predict import carry

def entry(s,key,upper):
 x,y,z=s.xyz(key);half=ITEMS[key][3]
 if ITEMS[key][1]!='box' or z-half>.005:raise ValueError('侧夹需要桌面上的方块作为底座')
 # Keep the underside of the palm above the payload while fingertips overlap the base.
 h=max(2*half+.070,(s.xyz(upper)[2]+ITEMS[upper][3]+.016) if upper else .095)
 if h>2*half+.076:raise ValueError('上层过高，侧向进指空间不足')
 options=[]
 for sign in [-1,1]:
  start=x+sign*.138
  if abs(start)>.476:continue
  gap=min([np.hypot(p[0]-np.clip(p[0],min(start,x),max(start,x)),p[1]-y)
           for q in ITEMS if q not in (key,upper) for p in [s.xyz(q)]]+[1.])
  if gap>.104:options.append((gap,sign))
 if not options:raise ValueError('左右两侧通路均被占用')
 return max(options)[1],h

def pick(s,k):
 from spatial import atop
 upper=atop(s,k)
 if upper and atop(s,upper):raise ValueError('仅支持两层水平堆叠')
 sign,h=entry(s,k,upper)
 x,y,z=s.xyz(k)
 s.phase='侧方让位';s.focus=k
 yield from s.high();yield from s.open()
 yield from s.go(x+.138*sign,y,.258)
 yield from s.go(x+.138*sign,y,h)
 s.phase='从左侧进指' if sign<0 else '从右侧进指'
 s.payload=upper;s.side=k
 yield from s.go(x,y,h);yield from s.wait(.12)
 s.phase='夹紧底层'
 yield from s.squeeze(k,8);s.held=k
 s.phase='预测并提起'
 yield from carry(s,[x,y,h+s.lift_mm/1000],k,upper,1.05)
 s.phase='检查上层稳定'
 yield from s.wait(.55)
 if s.xyz(k)[2]-z<s.lift_mm/1000-.015:raise ValueError('底层提升不足')
 s.lifted=True

def put(s,zone):
 k=s.held;x,y=s.destination(k,zone)
 s.phase='预测并搬运'
 yield from carry(s,[x,y,.244],k,s.payload,max(.95,np.linalg.norm(s.target[:2]-[x,y])*4))
 s.phase='整体下放'
 z=s.xyz('palm')[2]-s.xyz(k)[2]+ITEMS[k][3]+.001
 yield from s.move((x,y,z),seconds=1.1)
 yield from s.wait(.14)
 yield from s.open()
 yield from s.wait(.25)
 yield from s.high()
 yield from s.wait(.5)
 if abs(s.xyz(k)[2]-ITEMS[k][3])>.004 or np.linalg.norm(s.xyz(k)[:2]-[x,y])>.03:raise ValueError('落点偏差过大')
 s.payload=None;s.side=None
