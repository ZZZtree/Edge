from servo50 import *
import servo50
from soft import Station
servo50.Station=Station
class FaultTri(Tri):
 def read(self,a,tag):return super().read(a,"soft"+tag)
m=build(2);cam=FaultTri(m,2)
try:
 with (out/'soft.jsonl').open('w') as f:
  for mode in ['fixed','servo']:
   for dx in [0,12]:
    a=bench(2,m,cam,dx,mode,lambda k,o,r:r)
    for q in a['frames']:
     old=q['tag'];q['tag']='soft'+old
     for i in range(3):
      # Saved separately by soft_capture.
      assert (out/(q['tag']+'_'+str(i)+'.jpg')).exists()
    print(json.dumps(a,ensure_ascii=False),file=f,flush=True)
    print(mode,dx,a['reason'],a['frames'][-1],flush=True)
finally:cam.close()
