from probe import Tier,CDLL,c_void_p,c_size_t
import json
g=CDLL('./load.so');g.reserve.restype=c_void_p;g.release.argtypes=[c_void_p];g.freegpu.restype=c_size_t
g.startgpu(1,1)
assert g.freegpu()>1024*2**20
out=[]
for adaptive in (False,True):
 c=Tier(g,True);rejected=0;ok=0
 for t in range(48):
  load=(0,16,32,48,64,80,96,112)[t%8]
  p=g.reserve(load) if load else None
  budget=min(128,192-load) if adaptive else 128
  c.fetch('prefix',32,budget)
  c.fetch('ctx'+str(t%3),32,budget)
  used=sum(v[0] for v in c.hot.values())
  if used+load>192:rejected+=1
  else:ok+=1
  if p:g.release(p)
 for n,p in c.hot.values():g.release(p)
 out.append(dict(adaptive=adaptive,ok=ok,rejected=rejected,hits=c.hits,evictions=c.evict))
print(json.dumps(out))
