from bench import *
def load(cpu,until):
 os.sched_setaffinity(0,{cpu})
 x=1
 while time.monotonic()<until:x=(x*13+1)%997
if __name__=='__main__':
 cpus=sorted(os.sched_getaffinity(0))
 for i in range(3):
  for separated in ([False,True] if i%2==0 else [True,False]):
   start=now()+.1
   q=mp.Queue()
   threads=[mp.Process(target=load,args=(cpus[-2],start+2)) for _ in range(3)]
   threads.append(mp.Process(target=tick,args=(start,2,cpus[-1] if separated else cpus[-2],q)))
   for t in threads:t.start()
   xs=q.get()
   for t in threads:t.join()
   print(json.dumps(dict(separated=separated,p99=pct(xs,.99),miss=sum(x>=1 for x in xs),count=len(xs))),flush=True)

