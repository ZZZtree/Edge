from queue_manager import Managed,C
from live import prompt
import json,time,sys
from pathlib import Path
clock=time.perf_counter
parts=['正方形','圆形','三角形','长方形']
slots=['正方形','三角形','长方形','圆形']
goals=['把三角形块堆叠到圆形块上面','把正方形放在长方形上面','把长方形放到对应槽位','把正方形放进正方形槽','把圆形放到三角形上面','把长方形放在正方形上面']
def encode(args):
 msg,text,_,_=prompt(*args)
 return f'<|im_start|>system\n{msg}<|im_end|>\n<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'.encode()
def run(v,args):
 x.reset(2)
 before=x.details()
 begin=clock()
 blobs=[encode(a) for a in args] if v==3 else []
 src=(C.c_char_p*len(blobs))(*blobs)
 prefix=x.lib.batch_begin(v,len(blobs),src)
 assert prefix>=0
 pre=(clock()-begin)*1000
 try:out=[x.plan(*a)[0] for a in args]
 finally:x.lib.batch_end()
 end=clock()
 after=x.details()
 assert before['used']==after['used']
 assert all(m['tokens']==m['processed']+m['saved'] for m in x.metrics)
 rec=dict(mode='ABCD'[v],prep=pre,prefix=prefix,wall=(end-begin)*1000,results=out,metrics=x.metrics,lease=after['alloc']-before['alloc'],release=after['release']-before['release'],peak=after['peak'],stats=x.stats())
 print('batch',rec['mode'],prefix,round(rec['wall']),out,rec['lease'],[m['saved'] for m in x.metrics],flush=True)
 return rec
x=Managed()
try:
 x.lib.batch_end.restype=None
 x.lib.batch_begin.argtypes=[C.c_int,C.c_int,C.POINTER(C.c_char_p)]
 args=[(g,parts,slots) for g in goals]
 x.plan(*args[0])
 for v in range(4):run(v,args[:2])
 with open('rc365/queue_results.jsonl','w') as f:
  for v in [0,1,2,3,3,2,1,0]:
   print(json.dumps(run(v,args)),file=f,flush=True)
  for v in [1,3]:
   mixed=[(g,parts if i%2==0 else parts[::-1],slots) for i,g in enumerate(goals[:4])]
   print(json.dumps(run(v,mixed)),file=f,flush=True)
finally:
 x.lib.batch_end();x.close()
