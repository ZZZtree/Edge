from local import local
from refine import guided
from graph import *
from detector import World
from time import perf_counter as clock
class Pipeline:
 def __init__(self,model,interval):
  self.net=model;self.interval=interval;self.old=None;self.idx=0
 def step(self,views,cams,t):
  start=clock()
  gray=[cv2.cvtColor(v,cv2.COLOR_RGB2GRAY) for v in views]
  refresh=self.old is None or t%self.interval==0 or not self.old[0]
  if refresh:
   batch=[(b,None) for b in self.net(views[:1])]
  else:
   batch=[local(a,b,old) for a,b,old in zip(self.gray,gray,self.old)]
  mid=clock()
  sets=[instances(views[0],*batch[0]),[],[]]
  if refresh:
   for j,ls in enumerate(sets):
    choices=set()
    for o in ls:
     opts=[(np.linalg.norm(p['uv']-o['uv']),p['id']) for p in (self.old[j] if self.old else []) if p['id'] not in choices and np.linalg.norm(p['color']-o['color'])<60]
     if opts and min(opts)[0]<24:o['id']=min(opts)[1]
     else:self.idx+=1;o['id']=self.idx
     choices.add(o['id'])
  seg=clock()
  state=describe(guided(cams,views,[list(s) for s in sets]),t,refresh)
  self.old=sets;self.gray=gray
  state['refresh']=refresh
  state['ms']=[round(v*1000,3) for v in (mid-start,seg-mid,clock()-seg,clock()-start)]
  return state
