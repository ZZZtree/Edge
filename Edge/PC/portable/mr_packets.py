from motion.chunks import execute_chunks
from motion.runtime import *
import json
from pathlib import Path
rt=Runtime();z=np.zeros(7);q=np.vstack([z,smooth(z,np.array([0,-.35,0,0,0,0,0]))])
packets=[dict(seq=i,revision=0,dt=.001,q=q[j:j+51].copy()) for i,j in enumerate(range(0,len(q)-1,50))]
results={}
for key,value in [('dt',.002),('seq',3),('revision',1),('q',np.ones((2,7)))]:
 p=copy.deepcopy(packets);p[1][key]=value
 try:execute_chunks(rt,p,0)
 except Reject as e:results[key]=str(e)
 else:raise AssertionError
 assert rt.d.time==0
results['valid']=execute_chunks(rt,packets,0)
print(results)
Path('results/mr_packets.json').write_text(json.dumps(results,indent=2))

