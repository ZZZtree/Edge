"""Measure current scheduler with simulated delays, plus genuine DAG/WAL costs."""
import os,sys,time,json,statistics,threading,psutil,math
from pathlib import Path
sys.path.insert(0,os.getcwd())
from dualloop import demo
from dualloop.journey import Journal
clock=time.monotonic
out=Path(sys.argv[1]);out.mkdir(exist_ok=False)
def result(tag,**data):
 with (out/"summary.jsonl").open('a') as f:print(json.dumps(dict(tag=tag,**data)),file=f)
def p95(a):return sorted(a)[math.ceil(len(a)*.95)-1]
def dag(n,trial):
 j=Journal(out/'dag.db')
 tasks={str(k):dict(deps=[str(k-1)] if k else [],description="observe target stage") for k in range(n)}
 key=f"{n}-{trial}"
 t=clock()
 j.plan(key,0,tasks)
 times=[]
 for i in range(n):
    s=clock()
    rev,names=j.ready(key)
    assert names==[str(i)]
    token=j.start(key,rev,names[0])
    j.finish(key,token,names[0],True,dict(ok=True),world=[.123]*800)
    times.append(1000*(clock()-s))
 elapsed=clock()-t
 assert len(j.events(key))==2*n+1
 j.close()
 result("dag",n=n,trial=trial,elapsed=elapsed,ms=times,p95=p95(times))
def motor(c):
 c.phase("approach")
 for k in range(10):
    c.check(); time.sleep(.001)
 return dict(ok=True,stage="done")
def slow(req):time.sleep(.008);return "观"
request=demo.order(815,'观')
def pipeline(window,i):
 e=demo.Engine(slow,motor)
 try:
    t=clock()
    jobs=[]
    for k in range(100):
        if k>=window:assert jobs[k-window].result(3)['status']=='done'
        jobs.append(e.submit(request))
    assert all(f.result(5)['status']=='done' for f in jobs)
    seconds=clock()-t
    starts={r['id']:r['ms'] for r in e.events if r['event']=='submit'}
    lat=[r['ms']-starts[r['id']] for r in e.events if r['event']=='result']
    result("pipeline",window=window,trial=i,elapsed=seconds,p95=p95(lat),events=len(e.events))
 finally:e.close()
def cancel():
 rows=[]
 for delay in [.01,.1,.3]:
    entered=threading.Event()
    def blocked(req):entered.set();time.sleep(delay);return "观"
    e=demo.Engine(blocked,motor)
    try:
        a=e.submit(demo.order(815,'观'));assert entered.wait(3)
        t=clock();e.cancel();ret=clock()
        status=a.result(3)['status']
        result("cancel",inference_ms=delay*1000,return_ms=1000*(ret-t),confirm_ms=1000*(clock()-t),status=status)
    finally:e.close()
for i in range(3):
 for n in [10,50,100][::1 if i%2==0 else -1]:dag(n,i)
 for w in [1,4][::1 if i%2==0 else -1]:pipeline(w,i)
cancel()

