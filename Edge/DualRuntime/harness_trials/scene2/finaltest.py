from detector import World,root
import runtime,lean,optimized,cv2,numpy as np,json,torch
cv2.setNumThreads(1)
net=World()
for i in range(8):net(np.load(root/'r_9311.npz')['rgb'][:1 if i%2 else 3])
for pat,n in [('hold_',60),('d_9102',90),('d_9103',90)]:
 files=sorted(root.glob(pat+'*.npz'))
 assert len(files)==n
 for name,mod,interval in ([('raw',runtime,1),('guided',optimized,1),('lean',lean,1)] if n==60 else [('lean',lean,1),('track',lean,5)][::1 if pat.endswith('2') else -1]):
  rows=[]
  pipe=mod.Pipeline(net,interval)
  for t,f in enumerate(files):
   if n==60:pipe=mod.Pipeline(net,1)
   d=np.load(f);g=pipe.step(d['rgb'],d['cams'],t)
   g['file']=f.name;rows.append(g)
  (root/f'val_{pat}_{name}.json').write_text(json.dumps(rows))
  print(pat,name,torch.cuda.max_memory_allocated()/1048576,flush=True)
