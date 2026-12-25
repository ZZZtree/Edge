from managed import Managed,AdmissionError
from open_rig import OpenStation,mj,np
from concurrent.futures import ThreadPoolExecutor
import json,time
x=Managed()
def snap(name): print(name,json.dumps(x.details()),flush=True)
cam=None
try:
 snap('start')
 assert not any(x.loaded)
 k=OpenStation(8)
 cam=mj.Renderer(k.m,height=540,width=800)
 def render(i):
  c=mj.MjvCamera();mj.mjv_defaultCamera(c)
  c.lookat[:]=[-4,-.05,1.05];c.distance=3.;c.elevation=-49;c.azimuth=90+i*24
  cam.update_scene(k.d,camera=c)
  assert x.publish(i,lambda a:cam.render(out=a))
 render(0);render(1)
 with x.read(0) as (_,f,_),x.read(1) as (_,g,_):
  assert not np.array_equal(f,g)
  orig=f.copy();render(0)
  with x.read(0):
   render(0);assert not x.publish(0,lambda _:None)
  assert np.array_equal(orig,f)
 print('cameras',x.seq,x.detect(0),x.detect(1),flush=True)
 snap('vision')
 assert x.unload(1,False)
 assert x.details()['device']==0 and x.details()['reserved']>0
 x.detect(1)
 snap('reload_vision')
 def ask():return x.plan('把三角形块堆叠到圆形块上面',k.parts,k.slots)
 print(ask(),flush=True)
 with ThreadPoolExecutor(2) as pool:
  q=pool.submit(ask)
  for i in range(10):x.detect(i%2)
  assert not x.unload(0)
  assert q.result()[0]=='CB'
 snap('overlap');print('cached',x.metrics[-1])
 assert x.metrics[-1]['saved']>0
 orig=x.reserve
 x.reserve=x.headroom()+orig-1350
 x.maintain()
 snap('low');assert x.details()['kv']==0 and x.details()['context']==512
 print(ask(),x.metrics[-1],flush=True)
 assert x.metrics[-1]['saved']==0
 x.reserve=orig;x.maintain();snap('expand');assert x.details()['context']==1024
 step=x.native(k);step([0,0,.36,0]);first=x.details()['ns']
 assert x.sample(first)
 for _ in range(410):step([0,0,.36,0])
 d=x.details()
 assert d['samples']==2055 and x.sample(first)==None and x.sample(d['ns'])
 snap('ring')
 x.reserve=1000000
 x.maintain()
 try:ask();raise AssertionError('not rejected')
 except AdmissionError:pass
 step([0,0,.36,0])
 assert not any(x.loaded)
 snap('pressure')
 x.reserve=orig;x.maintain()
 assert ask()[0]=='CB';x.detect(0);snap('restored')
 x.idle=0;x.maintain();snap('idle')
 assert not any(x.loaded) and x.details()['used']==0
 print('PASS',x.stats(),flush=True)
finally:
 if cam:cam.close()
 x.close()
