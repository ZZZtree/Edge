from flow_player import FlowPlayer
from env7 import knots,sample
from infer7 import choose
from dualloop.color_perception import mask
from dualloop.rgb_camera import ColorRig
from scipy.interpolate import PchipInterpolator
import numpy as np
events=[]
def smooth(q,times,shape):
 t=np.linspace(0,1,int(sum(times)))
 u=t*t*(3-2*t)
 f=PchipInterpolator(np.r_[0,np.cumsum(times)]/np.sum(times),np.arange(len(q)))(u)
 return PchipInterpolator(np.arange(len(q)),q)(f)
class Agent(FlowPlayer):
 def transfer(self,k,o,path,watch):
  if k!='t0' or self.variant=='smooth':return super().transfer(k,o,path,watch)
  from dualloop.rgb_actions import build
  src,a,b,y=path;dst=1-src;x=o.x
  offset=-6 if self.variant=='low' else -16 if self.variant in ('inner','sync','probe') else (-int(self.variant[1:]) if self.variant.startswith('m') else 0)
  height=150 if offset else int(self.variant[2:])
  if offset:a=build(self.robot,x,y+abs(o.y)+offset,0)
  b=build(self.robot,x,y,0,height)
  def travel(j,z,h,t,n):self.move({j:(z,h,t)},n)
  self.blend({src:a[15],dst:b[height//10]},1300)
  travel(src,a,150,0,900);self.fingers([src]);watch('table')
  travel(src,a,0,90,700);watch('lift')
  self.slide(src,x,y+abs(o.y)+offset,90,-abs(o.y));watch('present')
  travel(dst,b,height,120,350+6*(height-150));watch('open')
  self.fingers([dst]);watch('grip')
  if self.variant=='sync':self.move({dst:(b,120,138),src:(a,90,99)},300)
  else:travel(dst,b,120,144 if self.variant=='probe' else 132,400 if self.variant=='probe' else 200)
  watch('probe')
  if self.variant=='sync':self.move({dst:(b,138,120),src:(a,99,90)},300)
  else:travel(dst,b,144 if self.variant=='probe' else 132,120,400 if self.variant=='probe' else 200)
  watch('back')
  self.fingers([src],False);self.slide(src,x,y+offset,90,140-offset)
  self.wait(500);watch('alone')
  self.slide(dst,x,y,120,100);self.wait(250)
  request=watch('carry')
  dest=(435,575)[int(k[1])]
  # One bounded image-based correction at carry height, then reobserve before descent.
  dest+=request or 0.
  end=build(self.robot,dest,y+100,0)
  self.blend({dst:end[12]},300)
  if request:watch('aligned')
  low=8 if self.variant=='low' else 26
  travel(dst,end,120,low,800);self.fingers([dst],False)
  travel(dst,end,low,150,800);self.wait(500);watch('done')

 def slide(self,j,x,y,z,dy):
  if self.variant!="smooth" or j!=1 or dy>=0 or z!=90:return super().slide(j,x,y,z,dy)
  q=knots(self.robot,j,self.q[j,:7],x,y,z,dy)
  ts=choose(x,-dy,len(q)-1,'ppo')
  a=smooth(q,ts,self.variant)
  base=self.q.copy()
  def fn(i):
   cmd=base.copy();cmd[j,:7]=a[i];return cmd
  self.play(len(a),fn)
def init(variant,tab):
 events.clear()
 Agent.variant=variant
 tab.Player=FlowPlayer if variant=='old' else Agent
