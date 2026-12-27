from dualloop import rgb_table as tb
import os,time,json,cv2,sys,numpy as np
from pathlib import Path
C=Path(os.environ['C'])
cv2.setNumThreads(1)
old=tb.Player.pair
def pair(self,paths,watch):
 def hook(s):
  watch(s)
  if s=='lift' and 'p00' in paths and case=='drop':
   self.fingers([paths['p00'][0]],False)
   self.wait(300)
 return old(self,paths,hook)
tb.Player.pair=pair
for seed in map(int,sys.argv[1:]):
 for case in ['clean','miss','drop']:
  path=C/(case+str(seed))
  if path.exists():continue
  def display(label,ims,*unused):
   if label.startswith('p00') or label=='initial':
    for j,im in enumerate(ims):
     cv2.imwrite(str(path/(label+str(j)+'.png')),cv2.cvtColor(im,cv2.COLOR_RGB2BGR))
  r=tb.run(path,seed,span=10,mode='local',display=display,recovery='off',fault='skip_one' if case=='miss' else '')
  print('result',case,r.get('obs',{}).get('p00'),flush=True)
