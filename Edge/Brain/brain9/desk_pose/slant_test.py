from oblique import setup,attempt,np
from slant import candidates
import sys
b,o=setup(int(sys.argv[1]))
try:
 for v in candidates(b,o,None,False):
  r=attempt(b,o,v,carry=False)
  print(v,b.config,r['reason'],r['audit_ok'],r['delta'],flush=True)
finally:b.close()
