import psutil
import subprocess as sp,sys,time,os,re,json
from pathlib import Path
name=sys.argv[1]
out=Path('perf')/name
env=dict(os.environ,PYTHONPATH=os.getcwd()+':'+os.getcwd()+'/deps',MUJOCO_GL='egl',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',LD_LIBRARY_PATH=os.getcwd()+'/deps/mujoco:'+os.getcwd()+'/vosk:/usr/local/cuda/lib64:'+os.path.expanduser('~/llama.cpp/build/bin')+':'+os.getenv('LD_LIBRARY_PATH',''))
if name.startswith("cache"):env["KEEP_PREFIX"]="1"
if name.startswith('fixed'):env['FIX32']='1'
env['BASE']=str(int(name.startswith('base')))
with open(str(out)+'.log','w') as log,open(str(out)+'.jsonl','w') as fp:
 t=sp.Popen(['tegrastats','--interval','250'],stdout=sp.PIPE,text=True)
 try:
  p=sp.Popen(['/usr/bin/python3','-u','perf/run.py',str(out),'G','23'],env=env,stdout=log,stderr=log)
  for line in t.stdout:
   if p.poll()!=None:break
   row={'time':time.monotonic(),'soc':line.strip()}
   for i,pid in enumerate([p.pid]+[child.pid for child in psutil.Process(p.pid).children()]):
    d=Path('/proc')/str(pid)
    try:
     stats={k:int(v) for k,v in re.findall(r'^(VmRSS|Threads|VmHWM|RssAnon|RssFile|RssShmem|VmSwap):\s+(\d+)',(d/'status').read_text(),re.M)}
     tasks={}
     for j in (d/'task').iterdir():
      a=(j/'stat').read_text().rsplit(')',1)[1].split()
      tasks[j.name]=int(a[11])+int(a[12])
     stats['ticks']=tasks
     row['sim' if not i else 'worker']=stats
    except OSError:pass
   print(json.dumps(row),file=fp,flush=True)
 finally:t.terminate();t.wait()
 sys.exit(p.wait())
