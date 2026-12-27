from env7 import *
w=setup(8400,2,span=10,rgb=True)
for i in range(8400,8412):
 data=dict(np.load(F/f's{i}.npz'))
 n=len(data['q'])-1
 for t in (28,32):
  times=np.full(n,t)
  err,pos=sim(w,data,times)
  print(json.dumps([i,'fixed'+str(t),err,times.tolist(),pos]),flush=True)
