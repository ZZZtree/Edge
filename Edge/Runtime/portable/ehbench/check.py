from lifecycle import *
from tempfile import TemporaryDirectory
from threading import Event,Thread
import json,time
def test():
 start=Event();release=Event();records=[]
 def old(x):start.set();release.wait(3);return x*2
 m=ModelSlot('v1',old)
 t=Thread(target=lambda:records.append(m.invoke(4)));t.start();assert start.wait(2)
 assert not m.swap('bad',lambda:lambda x:0,1,lambda y:y==2)
 assert m.swap('v2',lambda:lambda x:2*x if x==1 else -1,1,lambda y:y==2)
 a=m.invoke(4);assert a==(1,'v2',-1)
 assert m.report(a[0],a[2]==8)
 release.set();t.join()
 assert records==[(0,'v1',8)] and m.invoke(4)==(2,'v1',8)
 assert not m.report(1,False)
 with TemporaryDirectory() as d:
  c=Cache(d,3<<20)
  for key in ['kv:v1','history:v2','history:v3']:c.put(key,bytes(2<<20 if key.startswith('kv') else 1<<20))
  assert c.prefetch('kv:v1').result()
  with c.lease('kv:v1') as blob:
   assert c.prefetch('history:v2').result()
   assert not c.resize(1<<20)
   assert c.prefetch('history:v3').result()
   assert 'history:v2' not in c.hot
  assert c.resize(1<<20)
  c.close()
 p=Plan()
 for name,deps,dt,mb in [('scene',[],2,4),('vision',['scene'],8,32),('voice',['scene'],5,8),('plan',['vision','voice'],70,64),('motion',['plan'],30,8)]:
  p.add(name,deps,dt,mb)
 n=p.compile()
 assert n==64
 assert p.cancel('vision')=={'vision','plan','motion'}
 p.feedback('voice',50);p.compile()
 assert p.t['plan'][0]==18.25
 print(json.dumps(dict(rollback=m.current[0],peak_mib=n,offsets=p.block,invalid=sorted(p.invalid),prefetch='pass')))
if __name__=='__main__':test()

