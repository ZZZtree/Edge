from task_evaluator import Monitor
from dualloop import rgb_table as tb
from pathlib import Path
import os,sys,numpy as np
C=Path(os.environ['C']);original=tb.ColorRig.snap;pair=tb.Player.pair
def injected(self):
 v=original(self)
 if case=='blind' and 5750<=self.w.ticks<7300:return tuple(np.zeros_like(im) for im in v)
 return v
def release(self,paths,watch):
 def h(s):
  watch(s)
  if case=='drop' and s=='lift' and 'p00' in paths and not hasattr(self,'injected'):
   self.injected=True;self.fingers([paths['p00'][0]],False);self.wait(300)
 return pair(self,paths,h)
tb.Player.pair=release;tb.ColorRig.snap=injected
for name in sys.argv[1:]:
 case,seed=name.split('-')
 m=Monitor(C/'outbox',name,'蓝柱向左，绿柱向右，长杆交换',C/'weights.json',novel=case=='full')
 result=tb.run(C/name,int(seed),span=10,mode='full' if case=='full' else 'local',fault={'miss':'skip_one','persist':'persistent'}.get(case,''),evaluator=m,object_life=True)
 print(name,result.get('error'),[(e['node'],e['reason']) for e in m.log if e['status']!='RUNNING'],flush=True)
