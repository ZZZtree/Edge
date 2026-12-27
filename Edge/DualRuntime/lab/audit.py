import time,os,sys,json,threading,psutil
from pathlib import Path
sys.path.insert(0,os.getcwd())
out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=False)
t=time.monotonic
start=t()
stop=threading.Event()
def monitor():
 p=psutil.Process()
 with (out/'resource.jsonl').open('w') as f:
  while not stop.is_set():
   group=[p]+p.children(recursive=True)
   temp=Path('/sys/class/thermal/thermal_zone0/temp')
   try:
    record=dict(elapsed=t()-start,processes=len(group),threads=sum(x.num_threads() for x in group),main_mib=p.memory_info().rss/2**20,rss_sum_mib=sum(x.memory_info().rss for x in group)/2**20,available_mib=psutil.virtual_memory().available/2**20,cpu_s=sum(sum(x.cpu_times()[:2]) for x in group),temp=int(temp.read_text())/1000 if temp.exists() else None)
    print(json.dumps(record),file=f,flush=True)
   except psutil.Error:pass
   stop.wait(.5)
th=threading.Thread(target=monitor,daemon=True)
th.start()
from dualloop import longrun as l,demo
f=(out/'timing.jsonl').open('w')
def track(obj,func):
 orig=getattr(obj,func)
 def wrap(*a,**kw):
  s=t()
  try:return orig(*a,**kw)
  finally:
   print(json.dumps(dict(t=s-start,fn=func,s=t()-s,key=a[2] if func=='chain' else None)),file=f,flush=True)
 setattr(obj,func,wrap)
for obj,func in [(l,'chain'),(demo,'run_one'),(l,'place'),(l.Journal,'start'),(l.Journal,'finish'),(l.Memory,'add'),(demo.Brain,'__call__'),(demo.Brain,'__init__')]:track(obj,func)
try:l.main()
finally:
 stop.set();th.join();f.close()
 print("total",t()-start)
