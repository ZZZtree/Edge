from conservative import Conservative
from detector import World,root
import cv2,json,numpy as np
cv2.setNumThreads(1)
net=World()
for _ in range(8):net(np.load(root/'d_9127_normal_00.npz')['rgb'][:1])
for seed in (9127,9128):
 p=Conservative(net);rows=[]
 for t,f in enumerate(sorted(root.glob(f'd_{seed}_*.npz'))):
  d=np.load(f);g=p.step(d['rgb'],d['cams'],t);g['file']=f.name;rows.append(g)
 assert len(rows)==90
 (root/f'val{seed}_safe.json').write_text(json.dumps(rows))
 print(seed,len(rows),flush=True)
