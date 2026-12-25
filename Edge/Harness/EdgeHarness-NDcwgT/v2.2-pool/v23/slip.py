"""Replay sampled object translations at the end of each segment."""
import sys
from stack import *
r=Mixed(START)
for run in sys.argv[1:]:
 for path in sorted((Path(__file__).parent/run).glob('*.npy')):
  p=[]
  for q in np.load(path)[-13:]:
   r.d.qpos[:]=q
   mj.mj_forward(r.m,r.d)
   p.append(np.stack([r.xyz(i) for i in range(3)]))
  print(run,path.name,'mm first-to-last of final 13 frames',np.linalg.norm(p[-1]-p[0],axis=1)*1000)
