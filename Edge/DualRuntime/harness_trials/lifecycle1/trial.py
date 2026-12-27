from dualloop import rgb_table as tab
from dualloop.color_perception import mask
from pathlib import Path
import sys,os,numpy as np,cv2
E=Path(os.environ['E'])
scenario=sys.argv[1];mode=sys.argv[2];seed=int(sys.argv[3])
orig=tab.ColorRig
class Rig(orig):
 def snap(self):
  ims=super().snap()
  t=self.w.ticks
  if 5700<t and not hasattr(self.w,'at_done'):
   if scenario in ('push','hard'):
    w=self.w;dof=w.m.jnt_dofadr[w.m.body_jntadr[w.m.body('p10').id]]
    w.d.qvel[dof+1]=.62 if scenario=='push' else 1.22
   self.w.at_done=True;return ims
  if scenario in ('shift','free','lost','depend','blind','linger') and 5700<t< (7600 if scenario=='linger' else 6600 if scenario not in ('blind','lost') else (10000 if scenario=='lost' else 50000)):
   im=ims[0].copy()
   x,y=((575,385) if scenario=='shift' else (435,545))
   u=int(480-y*436.5/((x-25.43+503)*.7071));v=int(300+(503-x+25.43)*436.5/(x-25.43+503))
   z=mask(im,'blue');_,label,st,cent=cv2.connectedComponentsWithStats(z)
   k=1+np.linalg.norm(cent[1:]-[u,v],axis=1).argmin()
   if np.linalg.norm(cent[k]-[u,v])<25:
    a,b=np.where(label==k);pixels=im[a,b].copy();im[a,b]=[85,85,85]
    if scenario not in ('lost','blind'):im[a,b+(7 if (t//100)%2 else -7)]=pixels
    print('inject',t,scenario,flush=True)
   ims=(im,*ims[1:])
  return ims
tab.ColorRig=Rig
reads={'p10':['p00']} if scenario in ('read','lost','depend','blind') else ({'p10':['p00'],'p11':['p00']} if mode=='global' else {})
r=tab.run(E/f'{scenario}_{mode}_{seed}',seed,span=10,mode='full' if scenario=='full' else 'local',object_life=mode!='off',object_reads=reads)
