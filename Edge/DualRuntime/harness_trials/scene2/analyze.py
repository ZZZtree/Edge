import numpy as np,json,collections
from pathlib import Path
root=Path(__file__).parent
for tag in ['op','val']:
 for mode in ('full','fixed','event','memory','safe'):
  files=sorted(root.glob(tag+'*_'+mode+'.json'))
  if len(files)<2:continue
  times=[];stats=collections.Counter(); errors=[]
  for f in files:
   for r in json.load(open(f)):
    times.append(r['ms'][-1]);stats['calls']+=r['refresh']
    d=np.load(root/r['file']);gt=d['truth'];cam=d['cams'][0]
    p=(gt*.001-cam[:3])@cam[3:12].reshape(3,3)
    uv=p[:,:2]/(-p[:,2:])*[1,-1]*300/np.tan(np.deg2rad(cam[-1]/2))+[480,300]
    nodes=r['nodes'];seen=set();used=set()
    stats['pred']+=sum(n['base_m'] is not None for n in nodes)
    for dist,i,k in sorted((np.linalg.norm(q-n['center_px']),i,k) for i,n in enumerate(nodes) for k,q in enumerate(uv)):
     if i in used or k in seen or dist>15:continue
     seen.add(k);used.add(i);n=nodes[i];stats['2d']+=1
     if n['base_m'] is None:continue
     err=np.linalg.norm(np.array(n['base_m'])*1000-gt[k]);errors.append(err)
     stats['hit']+=int(err<15);stats['gt30']+=int(err>30)
     if n['source']=='estimate':stats['estimated']+=1;stats['ehit']+=int(err<15)
     if n['source']=='filtered':stats['filtered']+=1;stats['fhit']+=int(err<15)
  print(tag,mode,dict(stats),'avg,p50,p95',np.round([np.mean(times),*np.percentile(times,[50,95])],2),'err',np.round(np.percentile(errors,[50,95]),2))
if (root/'planning.jsonl').exists():
 for mode in ('full','slice'):
  r=[json.loads(l)for l in open(root/'planning.jsonl')if json.loads(l)['mode']==mode]
  print(mode,len(r),sum(x['correct'] for x in r),np.mean([x['ms']for x in r]),np.median([x['ms']for x in r]))
