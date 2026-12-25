from managed import Managed,AdmissionError,np
import json,time,psutil,gc
from pathlib import Path
x=Managed()
p=psutil.Process()
a=['正方形','圆形','三角形','长方形'];b=['正方形','三角形','长方形','圆形']
def ask():
 t=time.perf_counter()
 ans=x.plan('把三角形块堆叠到圆形块上面',a,b)
 assert ans[0]=='CB'
 return round(1000*(time.perf_counter()-t),2)
def image():
 return x.frame(np.zeros((540,800,3),np.uint8))
f=open('rc365/memory_live.jsonl','w')
def snap(tag,ms=None):
 d=x.details()
 print(json.dumps(dict(tag=tag,ms=ms,rss=p.memory_info().rss/1048576,avail=psutil.virtual_memory().available/1048576,cuda=x.history[-1][1],**d)),file=f,flush=True)
 print(tag,d['context'],d['used'],ms,flush=True)
try:
 snap('empty')
 image();snap('vision')
 snap('cold',ask())
 snap('hot',[ask() for _ in range(3)])
 assert x.headroom()>4096
 normal=x.reserve
 x.reserve=normal+x.headroom()-2370
 x.maintain();snap('before_pressure')
 assert x.budget==128
 burst=np.full(768*1024**2,99,np.uint8)
 t=time.perf_counter();x.maintain();snap('shrink',1000*(time.perf_counter()-t))
 assert x.details()['context']==512
 snap('low',[ask() for _ in range(3)])
 del burst;gc.collect()
 x.reserve=normal
 t=time.perf_counter();x.maintain();snap('restore',1000*(time.perf_counter()-t))
 assert x.details()['context']==1024
 x.reserve=100000
 x.maintain()
 for _ in range(20):
  try:ask();raise AssertionError
  except AdmissionError:pass
 snap('shed')
 assert x.events['refused']==20 and not any(x.loaded)
 x.reserve=normal;x.maintain();snap('reload',ask())
 x.idle=0;x.maintain();snap('idle')
 print('PASS')
finally:x.close();f.close()
