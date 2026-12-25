import os,time,json,threading,sys,queue
from pathlib import Path
base=Path(__file__).parent/'ehbench/measure'
sys.path.insert(0,str(base))
from monitor import sample
os.environ['REQUEST_LOG']='../ehbench/measure/q256calls.jsonl'
from edgeharness import backend as e
original=e.x.apply_budget
def expanded():
 if e.x.budget==128 and e.x.headroom()>4096:e.x.budget=256
 return original()
e.x.apply_budget=expanded
def ask(key,prefix,tail):
 t=time.monotonic()
 y=e.ask(1,key,prefix,tail,'root ::= [AB]',None)
 return [t-start,time.monotonic()-start,y]
stop=threading.Event();q=queue.Queue()
try:
 e.ask(1,999,'选择手势，A侧握，B两指捏。','饮料罐','root ::= [AB]',None)
 start=time.monotonic()
 thread=threading.Thread(target=sample,args=(start,stop,q,os.getpid()));thread.start()
 pairs=[]
 for i in range(6):
  for stage in [2]:
   prefix='工作台编号'+str(i*3+stage)+'。选择右手抓取手势，A侧握，B两指捏。只返回一个字母。'
   extra='需要先检查目标的位置和高度，注意手指与桌面的距离。抬升后水平移动并保持。'
   prefix+=extra*[0,2,5][stage]
   tail=['口红，直立','饮料罐，直立','胶棒，横放'][i%3]
   key=i*10+stage
   cold=ask(key,prefix,tail)
   hot=ask(key,prefix,tail)
   pairs.append([stage,key,cold,hot])
finally:
 stop.set()
 if 'thread' in globals():
  thread.join()
  (base/'q256power.json').write_text(json.dumps([pairs,q.get()]))
 e.f.close();e.s.close();e.x.close()

