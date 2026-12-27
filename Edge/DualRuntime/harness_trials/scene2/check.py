from robust import Robust
import numpy as np
class Fake:
 def __init__(self):self.old=None;self.n=0
 def step(self,views,cams,t):
  self.n+=1;self.old=[[1]]
  pt=[.43,.32,-.21] if self.n<3 else None
  return dict(refresh=t==0,nodes=[dict(id=1,label='cylinder',center_px=[150.,210.],base_m=pt,last_detection_score=.6,mask_pixels=200,views=[0,1] if pt else [0])],ms=[0])
m=Robust(None);m.p=Fake()
def step(t,c=False):return m.step([np.zeros((600,960,3),dtype=np.uint8)],None,t,critical=c)
assert step(0)['refresh']
step(1)
n=step(2)['nodes'][0]
assert n['age']==1 and n['source']=='estimate' and n['require_recheck']
g=step(3,True);assert g['refresh'] and g['nodes'][0]['base_m'] is None
assert step(16)['nodes'][0]['base_m'] is None
print('pass: initial, missing, non-refreshing age, critical recheck, expiry')
