from task_evaluator import Monitor
from dualloop import rgb_table as tb
from pathlib import Path
import cv2,os
C=Path(os.environ['C'])
old=tb.ColorRig.snap
def snap(self):
 ims=old(self)
 if self.w.ticks>6000:
  top=ims[0].copy();top[300:380,40:155]=patch
  return (top,*ims[1:])
 return ims
tb.ColorRig.snap=snap
for seed in [301,302]:
 patch=cv2.imread(str(C/f'clean{seed}/p00_done0.png'))[300:380,40:155,::-1]
 for flag in [False,True]:
  name=f'conflict{int(flag)}-{seed}'
  m=Monitor(C/'outbox',name,'蓝柱左移',C/'weights.json',audit_rate=0) if flag else None
  tb.run(C/name,seed,mode='local',span=10,evaluator=m,fault='skip_one')
