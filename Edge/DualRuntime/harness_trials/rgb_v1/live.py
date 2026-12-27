from dualloop import rgb_table,rgb_scheduler
from pathlib import Path
import vision,sys,cv2,time,json
cv2.setNumThreads(1)
vision.original=rgb_table.detect
root=Path(__file__).parent
for seed,fast in [(9127,0),(9127,1),(9128,1),(9128,0),(9129,0),(9129,1)]:
    times=[]
    fn=vision.detect if fast else vision.original
    def measured(*args,**kwargs):
        t=time.perf_counter()
        try:return fn(*args,**kwargs)
        finally:times.append((time.perf_counter()-t)*1000)
    rgb_table.detect=rgb_scheduler.detect=measured
    r=rgb_table.run(root/f'run{seed}_{fast}',seed,8,'full',fault='normal',dynamic=True,stations=(360,450,540,630),two_chains=True)
    print('RESULT',json.dumps([seed,fast,r['wall'],sum(x[1] for x in r.get('scores',{}).values()),len(times),sum(times),r.get('error')]),flush=True)
