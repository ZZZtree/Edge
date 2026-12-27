import ctypes as C,json,time,os,sys,threading,traceback
from pathlib import Path
import numpy as np,cv2
from exp import features,World
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).parent
cv2.setNumThreads(1)
now=time.monotonic
net=World()
backend=ThreadPoolExecutor(1,thread_name_prefix="WorldGPU")
frames=[np.load(root/f'case{i:02d}.npz')['rgb'] for i in range(19)]
L=C.CDLL(str(root/'libtest.so'))
cb=C.CFUNCTYPE(C.c_int)
L.submit_world.argtypes=[C.c_int,cb]
for name in ('start_eh','reset_eh','direct43','stop_eh','select44','stats_eh'):getattr(L,name).restype=None
L.start_eh(str(Path.home()/'models/qwen3.5-9b-q4_k_m.gguf').encode())
assert L.load_eh(0)==0
def configure(mode):
 direct=mode.startswith('D')
 L.reset_eh(0 if direct else 2)
 if direct:L.direct43(1)
 else:assert L.workers42(4)==0
 L.select44(1+(int(mode[1:])<<8))
def vision(i,managed):
 state={};times=[]
 def invoke(j,fn):
  def wrap():
   times.append(now())
   try:state[j]=fn();return 0
   except Exception:traceback.print_exc();return -1
  rc=L.submit_world(j,cb(wrap)) if managed else wrap()
  if rc:raise RuntimeError('callback')
 v=frames[i];t=now()
 invoke(0,lambda:backend.submit(net,v[:1]).result())
 invoke(1,lambda:features(lambda _:state[0],v,None,'seg'))
 return state[1],(times[0]-t)*1000
def ask(data):
 t=now()
 head='<|im_start|>system\n你是机器人助手，按要求返回目标中心。<|im_end|>\n<|im_start|>'
 tail='user\n目标列表[颜色,x,y]：'+json.dumps(data,ensure_ascii=False,separators=(',',':'))+'。找到桌面上横放的橙色短圆柱，忽略机械手指和背景。返回它在头部画面的中心点，横纵坐标分别归一化到0至999，原点在左上。左半边用L，右半边用R。格式为L 123 456或R 678 456。如果没有橙色短圆柱只输出N。<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
 gram='root ::= "N" | [LR] " " [0-9] [0-9] [0-9] " " [0-9] [0-9] [0-9]'
 text=C.create_string_buffer(4096);v=(C.c_double*11)();trace=(C.c_int64*544)()
 rc=L.ask41(None,trace,head.encode(),tail.encode(),gram.encode(),text,v)
 if rc:raise RuntimeError(rc)
 return dict(answer=text.value.decode(),ms=1000*(now()-t),ttft=(trace[2]/1e9-t)*1000,blocks=trace[4],saved=trace[5],tokens=trace[7],yields=v[5]+v[6])
def test(mode,interval,count,plans):
 configure(mode);managed=mode[0]=='H'
 ask(ref[0]);vision(0,managed)
 start=now()+.05
 def sleep(t):time.sleep(max(0,t-now()))
 def stream():
  rows=[]
  for j in range(count):
   target=start+interval*j/1000;sleep(target)
   t=now();i=1+j%18
   data,q=vision(i,managed)
   end=now()
   rows.append(dict(i=i,dispatch=q,age=1000*(end-target),service=1000*(end-t),same=data==ref[i]))
  return rows
 def language():
  rows=[]
  for k in range(plans):
   i=[2,3,6][k];sleep(start+interval*k*count/plans/1000)
   rows.append(dict(i=i,**ask(ref[i])))
  return rows
 with ThreadPoolExecutor(2) as pool:
  a=pool.submit(stream);b=pool.submit(language);vs=a.result();qs=b.result()
 elapsed=1000*(now()-start)
 stats=(C.c_double*8)();L.stats_eh(stats)
 print(mode,interval,'visual',np.round(np.percentile([x['age']for x in vs],[50,95]),1),'ontime',sum(x['age']<=interval for x in vs),'plan',[(q['answer'],round(q['ms']),q['blocks'],q['yields'])for q in qs],list(stats),flush=True)
 return dict(mode=mode,interval=interval,vs=vs,qs=qs,stats=list(stats),elapsed=elapsed)
try:
 configure('D512')
 ref=[vision(i,False)[0] for i in range(19)]
 print('warm',ask(ref[2]),flush=True)
 for mode in ['D512','H32','D16']:
  configure(mode);ask(ref[0]);ask(ref[2]);ask(ref[3]);vision(0,mode.startswith('H'))
 cases=['D512','H512','D32','H32','D16','H16']
 with (root/(sys.argv[1]+'.jsonl')).open('w') as out:
  for k in range(int(sys.argv[2])):
   for interval in map(int,sys.argv[3:]):
    for mode in ((cases[k:]+cases[:k])[::1 if k%2==0 else -1]):
     row=test(mode,interval,24,2)
     print(json.dumps(row,ensure_ascii=False),file=out,flush=True)
finally:backend.shutdown();L.stop_eh()
