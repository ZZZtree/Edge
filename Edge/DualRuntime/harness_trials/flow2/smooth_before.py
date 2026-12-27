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
 def slide(self,j,x,y,z,dy):
  if j!=1 or dy>=0 or z!=90:return super().slide(j,x,y,z,dy)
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
