from oblique import setup,attempt,np
from slant import candidates
from range_run import Servo
class Trace(Servo):
 def step(self,d,q):
  super().step(d,q)
  samples.append(abs(d.qpos[33]))
import sys
b,o=setup(int(sys.argv[1]))
try:
 for v in candidates(b,o,None,False):
  samples=[]; r=attempt(b,o,v,carry=False,servo=Trace);print("peak",np.degrees(max(samples,default=0)))
  print(v,b.config,r['reason'],r['audit_ok'],r['delta'],flush=True)
finally:b.close()
