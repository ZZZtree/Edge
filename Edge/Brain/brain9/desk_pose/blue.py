from PoseDesk import *
from sense3 import detect
from slant import candidates
from upright import trial
import sys
layout=[[-141,-75,52],[131,89,28],[-18,-16,-32],[111,-38,-22]]
def test(hand):
 b=Desk(layout,1)
 b.carry_requested=False
 try:
  o=detect(b.capture(b.d),b.seed,.255,True)
  print(o,configure(b,o,2),flush=True)
  b.elbow_search=True
  for v in list(candidates(b,o,hand,False,14))+[[0,0,0,0,0,z] for z in (0,-2,2)]:
   saved=b.d
   r=attempt(b,o,v,True,hand=hand,carry=False)
   print(hand,v,r["reason"],r["audit_ok"],r["delta"],flush=True)
   if r['accept'] and r['audit_ok']:
    for sign in [-1,1]:
     for spin in [0,15,-20,35,-45]:
      status=trial(b,sign,spin,0)
      print(sign,spin,status,flush=True)
      if status=='upright':return
   b.d=saved
 finally:b.close()
if __name__=='__main__':test(sys.argv[1])
