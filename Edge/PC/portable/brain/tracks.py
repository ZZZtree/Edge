"""Track unlabeled metric detections with a gated assignment."""
from scipy.optimize import linear_sum_assignment
import numpy as np
class Tracks:
 def __init__(self):self.live={};self.next=0
 def update(self,xyz):
  pts=np.array(xyz);ids=list(self.live);matched={}
  if ids and len(pts):
   cost=np.linalg.norm(np.array([self.live[i][0] for i in ids])[:,None,:]-pts[None,:,:],axis=2)
   for j,k in zip(*linear_sum_assignment(np.where(cost<.055,cost,1e3))):
    if cost[j,k]<.055:matched[int(k)]=ids[j]
  for i in ids:
   self.live[i][1]+=1
   if self.live[i][1]>3:del self.live[i]
  for k,p in enumerate(pts):
   if k not in matched:matched[k]=self.next;self.next+=1
   self.live[matched[k]]=[p,0]
  return [matched[k] for k in range(len(pts))]

