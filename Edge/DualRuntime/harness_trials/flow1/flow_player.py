from dualloop.rgb_actions import Player,fit,target,mirror
from infer7 import choose
import numpy as np,time
class FlowPlayer(Player):
 policy='base'
 times=[]
 def slide(self,j,x,y,z,dy):
  if j!=1 or dy>=0 or z!=90:return super().slide(j,x,y,z,dy)
  n=int(abs(dy)/10)
  start=time.perf_counter()
  durations=choose(x,abs(dy),n,self.policy)
  self.times.append([x,dy,durations.tolist(),(time.perf_counter()-start)*1000])
  if self.policy=='base':return super().slide(j,x,y,z,dy)
  q=self.q[j,:7].copy()
  for d,t in zip(np.linspace(0,dy,n+1)[1:],durations):
   err,p=fit(self.robot,target(self.robot,1570,x,y+d,z-210.55,j=j),q,j)
   if err>.45 or np.max(abs(p-q))>.25:raise RuntimeError('slide_ik')
   self.blend({j:mirror(p) if j else p},int(t))
   q=p
