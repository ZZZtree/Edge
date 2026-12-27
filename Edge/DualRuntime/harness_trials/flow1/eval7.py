from env7 import *
from infer7 import choose
w=setup(8400,2,span=10,rgb=True)
for i in range(8400,8412):
 data=dict(np.load(F/f's{i}.npz'))
 for policy in ('base','fm','ppo','fixed'):
  n=len(data['q'])-1
  times=choose(*data['cond'],n,policy) if policy!='fixed' else np.full(n,48)
  err,pos=sim(w,data,times)
  print(json.dumps([i,policy,err,times.tolist(),pos]),flush=True)
