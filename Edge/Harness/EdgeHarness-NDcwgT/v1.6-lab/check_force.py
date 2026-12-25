"""Run with the project MuJoCo environment. No server or display required."""
import numpy as np
from lid import Lid
from spatial import Free,ITEMS
import control
def finish(gen):
 for _ in gen:pass
def trial(f,zone):
 s=Lid();s.setting=f
 for cmd in s.expand([('unscrew','lid'),('place',zone)]):
  finish(s.run(cmd))
  if cmd[0]=='grip':
   assert s.monitor and abs(s.normal-f)<.65
  if cmd[0]=='unscrew':
   assert s.off and s.released and s.height>.048 and s.lost==0
   hold=s.height
 assert s.done=={zone} and s.contact('lid')==0
 t=np.array([row for row in s.trace if row[1]=='逆时针旋松'],object)
 n=t[:,3].astype(float)
 delta=t[t[:,-1]==True][0]
 print(f'PASS {f} N {zone} mean={np.mean(n):.3f} N mae={np.abs(n-f).mean():.3f} N disengage={delta[9]:.2f} deg travel={delta[10]:.2f} mm raised={1000*hold:.2f} mm peak={s.peak:.2f} N')
def guard():
 s=Lid()
 try:s.expand([('place','right')])
 except ValueError:print('PASS premature placement rejected')
 else:raise AssertionError()
 s.friction=.40
 finish(s.grip_lid(10))
 try:finish(s.twist())
 except ValueError as e:
  assert not s.off and not s.released
  print('PASS excessive resistance stopped',e)
 else:raise AssertionError()
 s=Lid()
 finish(s.rotate(2.3,2.25))
 assert not s.released and abs(s.angle)<.005
 print('PASS rotating wrist without contact cannot open cap')
def free():
 for k in ITEMS:
  for op in ['turn_ccw','turn_cw','tighten','soften']:
   s=Free()
   plan=control.expand(s,[('pick',k),(op,k),('place','left')])
   for cmd in plan:finish(control.run(s,cmd))
   assert s.held is None and s.xyz(k)[0]<-.30
   print('PASS',k,op)
if __name__=='__main__':
 for f in [5,7,10,13,16]:
  for zone in ['left','right']:trial(f,zone)
 guard();free()
