from graph import *
from pathlib import Path
import json,sys
root=Path(__file__).parent
for f in sorted(root.glob(sys.argv[1]+'*.json')):
 rows=json.loads(f.read_text())
 if not isinstance(rows,list) or not rows or 'file' not in rows[0]:continue
 total,count,match,xyz,hit,three,sw,refresh=0,0,0,0,0,0,0,0
 errs=[];last={};ms=[]
 for row in rows:
  data=np.load(root/row['file']);cam=data['cams'][0];gt=data['truth']
  p=(gt*.001-cam[:3])@cam[3:12].reshape(3,3)
  uv=p[:,:2]/(-p[:,2:])*[1,-1]*300/np.tan(np.deg2rad(cam[-1]/2))+[480,300]
  nodes=row['nodes'];total+=len(gt);count+=len(nodes);ms.append(row['ms'][-1])
  xyz+=sum(o['base_m'] is not None for o in nodes);three+=sum(len(o['views'])==3 for o in nodes)
  refresh+=row['refresh']
  used=set();cur={}
  for dist,i,k in sorted((np.linalg.norm(q-o['center_px']),i,k) for i,o in enumerate(nodes) for k,q in enumerate(uv)):
   if i in used or k in cur or dist>15:continue
   used.add(i);match+=1;o=nodes[i];cur[k]=o['id']
   if 'hold_' not in f.name and 'r_' not in f.name and k in last and last[k]!=o['id']:sw+=1
   if o['base_m'] is not None:
    err=np.linalg.norm(np.array(o['base_m'])*1000-gt[k])
    errs.append(err);hit+=int(err<15)
  last=cur
 print(f.name,'gt nodes center15px xyz hit15mm three switch refresh',total,count,match,xyz,hit,three,sw,refresh,'err50/95',np.round(np.percentile(errs or [0],[50,95]),2),'avg p50 p95',np.round([np.mean(ms),*np.percentile(ms,[50,95])],2))
