from split import *
from pathlib import Path
import json,time
root=Path(__file__).parent
cv2.setNumThreads(1)
for pat in ['r_*','hold_*']:
 rows=[]
 for i,file in enumerate(sorted(root.glob(pat+'.npz'))):
    d=np.load(file);im=d['rgb'][0];row=dict(frame=file.stem)
    for k,fn in [('base',baseline),('fast',detect),('split',split)][::1 if i%2 else -1]:
        t=time.perf_counter_ns()
        obs=fn(im,True,4)
        row[k]=(time.perf_counter_ns()-t)/1e6
        try:res=pack(obs,4)
        except ValueError:res={}
        row[k+'_errors']={key:float(np.linalg.norm(np.array([res[key].x,res[key].y])-xyz[:2])) for key,xyz in zip(d['names'],d['truth']) if key in res}
    rows.append(row)
 print(pat,len(rows))
 for k in ['base','fast','split']:
    errors=[r[k+'_errors'] for r in rows]
    flat=[err for e in errors for err in e.values()]
    print(k,'complete',sum(len(e)==10 for e in errors),'all15mm',sum(len(e)==10 and max(e.values())<15 for e in errors),'ms',np.percentile([r[k] for r in rows],[50,95]),'mm',np.percentile(flat,[50,95,100]))
 (root/(pat[:-1]+'result.json')).write_text(json.dumps(rows))
