"""Independent contextual grasp ranker, never modifies the LLM."""
import numpy as np
from motion.execute import verified
def feature(r):
 h=r['v']['height']/100
 return [1,h,h*h,int(r['pose'][1])]
def fit(samples,l2):
 x=np.array([feature(r) for r in samples])
 y=np.array([[verified(r['branches'][k+'0']['full']) for k in 'AB'] for r in samples],float)
 w=np.zeros((4,2))
 for _ in range(500):
  p=1/(1+np.exp(-x@w))
  w-=.4*(x.T@(p-y)/len(x)+l2*w)
 return w.tolist()
def order(r,w):
 if isinstance(w,dict):
  x=min(d[0] for d in r['dims'][:2])
  return min(w['centers'],key=lambda k:abs(x-w['centers'][k]))
 a,b=np.array(feature(r))@w
 return 'AB' if a>=b else 'BA'
def evaluate(rows,w):
 success=count=cost=0
 for r in rows:
  for k in order(r,w):
   t=r['branches'][k+'0'];count+=1;cost+=t['pre']['ms']
   if t['pre']['pass0']:
    success+=verified(t['full']);break
 return [success,count,round(cost,2)]
def train(rows):
 train=[r for r in rows if r['i'] in [1,4,3,13,0,5,6,14] and r['g'] in [0,3]]
 val=[r for r in rows if r['i'] in [1,4,3,13,0,5,6,14] and r['g'] in [2,5]]
 test=[r for r in rows if r not in train+val]
 assert len(train)==len(val)==len(test)==16
 w=[[0.,1.],[0.,0.],[0.,0.],[0.,0.]]
 base=evaluate(val,w);best=base;log=[]
 for l in [.1,.01,.001,0]:
  new=fit(train,l);s=evaluate(val,new)
  accept=s[0]>=best[0] and s[1]<=best[1] and s[2]<best[2]
  if accept:w,best=new,s
  log.append([l,s,accept])
 centers={k:float(np.mean([min(d[0] for d in r['dims'][:2]) for r in train if verified(r['branches'][k[0]+'0']['full'])])) for k in ['AB','BA']}
 new=dict(centers=centers)
 s=evaluate(val,new)
 accept=s[0]>=best[0] and s[1]<=best[1] and s[2]<best[2]
 if accept:w=new
 log.append(['prototype',s,accept])
 return dict(shadow=new,weights=w,baseline=base,steps=log,test=evaluate(test,w))

