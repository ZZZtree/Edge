import cv2,numpy as np,time
from lean import Pipeline
from graph import describe
class Event:
 def __init__(self,net,memory=True):
  self.p=Pipeline(net,100000);self.memory=memory;self.last=-100;self.bank={};self.prev=None;self.lost=False
 def step(self,views,cams,t,critical=False):
  start=time.perf_counter()
  small=cv2.cvtColor(cv2.resize(views[0],(120,75)),cv2.COLOR_RGB2GRAY)
  delta=0 if self.prev is None else np.mean(cv2.absdiff(small,self.prev)>26)
  self.prev=small
  why='key' if critical or t==0 else 'age' if t-self.last>=12 else 'motion' if delta>.025 else 'lost' if self.lost and t-self.last>=3 else ''
  old=self.p.old
  g=self.p.step(views,cams,0 if why else t)
  g['frame']=t;g['cause']=why or ('empty' if g['refresh'] else 'track')
  if g['refresh']:self.last=t
  self.lost=bool(old and len(self.p.old[0])<len(old[0]))
  nodes=g['nodes'];seen=set()
  self.bank={i:o for i,o in self.bank.items() if t-o['t']<=10}
  for n in nodes:
   i=n['id'];seen.add(i);n['source']='detector' if g['refresh'] else 'template'
   n['fresh']=n['base_m'] is not None
   if n['fresh']:
    self.bank[i]=dict(t=t,p=n['base_m'],uv=n['center_px'])
   elif self.memory and i in self.bank:
    b=self.bank[i]
    if np.linalg.norm(np.subtract(n['center_px'],b['uv']))<3:
     n.update(base_m=b['p'],source='estimate',age=t-b['t'])
   n['require_recheck']=not n['fresh']
  g['occluded']=[dict(id=i,last_m=b['p'],age=t-b['t'],require_recheck=True) for i,b in self.bank.items() if i not in seen] if self.memory else []
  g['ms'][-1]=(time.perf_counter()-start)*1000
  return g
