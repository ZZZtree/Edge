"""Deterministic layout and grip tests. No language inference required."""
import sys
from cases import *
from spatial import touches
def play(s,plan,num):
 import numpy as np
 rng=np.random.default_rng(num)
 for cmd in control.expand(s,plan):
  for _ in control.run(s,cmd):
   if num and rng.random()<.0009:
    for j in range(int(rng.integers(1,80))):s.step()
 if isinstance(s,Lid):assert s.checked
 else:assert s.lifted and touches(s,'red','green')
def sweep():
 for i in range(12):
  s=Free();s.layout=i%6;s.reset();s.budget=[4,8,12][i%3];s.lift_mm=[80,102,140][(i//2)%3]
  try:
   play(s,STACK+[('place','right' if i%2 else 'left')],i)
   print('stack',i,'PASS',s.upper_hits,s.drift)
  except Exception as e:print('stack',i,'FAIL',e,s.phase,s.upper_hits,s.drift,s.gaps)
 for i in range(6):
  s=Lid();s.setting=[5,7,9,10,13,16][i];s.budget=[4,8,12][i%3]
  try:
   play(s,UNDER,i);print('bottle',i,'PASS',s.pos())
  except Exception as e:print('bottle',i,'FAIL',e,s.phase,s.pos(),s.xyz('lid'))
if __name__=='__main__':sweep()
