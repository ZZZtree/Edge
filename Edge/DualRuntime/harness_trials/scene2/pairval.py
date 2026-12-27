import json,cv2,numpy as np
from detector import root,World
from event import Pipeline
from robust import Robust as Event
cv2.setNumThreads(1)
net=World()
for _ in range(8):net(np.load(root/'d_9127_normal_00.npz')['rgb'][:1])
for seed in [9127,9128]:
 files=sorted(root.glob(f'd_{seed}_*.npz'))
 assert len(files)==90
 for mode in ['full','fixed','event','memory'][::1 if seed==9127 else -1]:
  p=Pipeline(net,1 if mode=='full' else 5) if mode in ('full','fixed') else Event(net,mode=='memory')
  rows=[]
  for t,f in enumerate(files):
   d=np.load(f);g=p.step(d['rgb'],d['cams'],t)
   g['file']=f.name; rows.append(g)
  (root/f'val{seed}_{mode}.json').write_text(json.dumps(rows))
  print(seed,mode,sum(g['refresh'] for g in rows),np.mean([g['ms'][-1] for g in rows]),flush=True)
