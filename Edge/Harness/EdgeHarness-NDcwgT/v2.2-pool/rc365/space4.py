from predict4 import *
import gc,ctypes,resource
trim=ctypes.CDLL(None).malloc_trim
proc=psutil.Process()
mode=sys.argv[1]
rss=lambda:round(proc.memory_info().rss/1048576,2)
def load(n):
 t=now()
 k=Kitchen(n)
 print(n,now()-t,rss(),flush=True)
 return k
t=now()
a=load('fridge')
a.step([0,0,0,0])
spec=mj.mjtState.mjSTATE_INTEGRATION
state=np.empty(mj.mj_stateSize(a.m,spec))
mj.mj_getState(a.m,a.d,state,spec)
if mode=='swap':
 del a;gc.collect();trim(0)
b=load('box')
b.step([0,0,0,0])
if mode=='swap':
 del b;gc.collect();trim(0)
 a=load('fridge')
 mj.mj_setState(a.m,a.d,state,spec)
 mj.mj_forward(a.m,a.d)
check=np.empty_like(state)
mj.mj_getState(a.m,a.d,check,spec)
print('diff',np.max(abs(check-state)))
a.step([0,0,0,0])
print(json.dumps(dict(mode=mode,seconds=now()-t,rss=rss(),peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,checkpoint=state.nbytes,pose=measure(a).tolist(),q=a.d.qpos.tolist())),flush=True)
