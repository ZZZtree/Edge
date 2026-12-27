from event import Event
from graph import *
import time
class Robust(Event):
 def __init__(self,model,memory=True):
  super().__init__(model,memory)
  self.anchors={}
  self.history={}
 def step(self,views,cams,t,critical=False):
  start=time.perf_counter()
  small=cv2.cvtColor(cv2.resize(views[0],(120,75)),cv2.COLOR_RGB2GRAY)
  delta=0 if self.prev is None else np.mean(cv2.absdiff(small,self.prev)>26)
  self.prev=small
  age=t-self.last
  why='key' if critical or t==0 else 'age' if age>=14 else 'lost' if self.lost and age>=5 else 'motion' if delta>.045 and age>=7 else ''
  old=self.p.old
  g=self.p.step(views,cams,0 if why else t)
  g['frame']=t;g['cause']=why or ('empty' if g['refresh'] else 'track')
  if g['refresh']:self.last=t
  self.lost=bool(old and len(self.p.old[0])<len(old[0]))
  self.history={i:[u for u in v if t-u[0]<=12] for i,v in self.history.items() if v and t-v[-1][0]<=12}
  for n in g['nodes']:
   i=n['id'];uv=n['center_px'];q=n['base_m'];n.update(fresh=q is not None,source='detector' if g['refresh'] else 'template',measurement=q)
   h=self.history.setdefault(i,[])
   if h and np.linalg.norm(np.subtract(uv,h[0][1]))>3:h.clear()
   if q is not None:h.append((t,uv,q))
   if self.memory and not critical and len(h)>=2:
    a=np.array([u[2] for u in h]);center=np.median(a,axis=0)
    if np.median(np.linalg.norm(a-center,axis=1))<.012:
     n.update(base_m=center.tolist(),source='filtered' if q is not None else 'estimate',age=t-h[-1][0])
   n['require_recheck']=q is None or n['source']=='filtered'
  ids={n['id'] for n in g['nodes']}
  g['occluded']=[dict(id=i,last_m=h[-1][2],age=t-h[-1][0],require_recheck=True) for i,h in self.history.items() if h and i not in ids] if self.memory else []
  g['edges']=describe([dict(id=n['id'],label=n['label'],confidence=n['last_detection_score'],uv=np.array(n['center_px']),area=n['mask_pixels'],views=n['views'],xyz=np.array(n['base_m']) if n['base_m'] is not None else None) for n in g['nodes']],t,g['refresh'])['edges']
  g['ms'][-1]=(time.perf_counter()-start)*1000
  return g
