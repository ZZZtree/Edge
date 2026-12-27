from pathlib import Path
import json,numpy as np
root=Path(__file__).parent
for name in ('rows','static'):
 rows=json.loads((root/(name+'.json')).read_text())
 print(name,len(rows))
 for k in ['base','fast','wrist','fusion','y0','y3','hybrid']:
  print(k,np.percentile([r[k] for r in rows],[50,95]))
 for k in ['same','n','proposals','yhits','yhits25']:print(k,sum(r[k] for r in rows))
 for k in ['raw','verified']:print(k,sum(r[k][0] for r in rows))
for name in ('r_result','hold_result'):
 rows=json.loads((root/(name+'.json')).read_text())
 for k in ['base','fast','split']:
  err=[r[k+'_errors'] for r in rows]
  print(name,k,'all15mm',sum(len(e)==10 and max(e.values())<15 for e in err),'ms',np.percentile([r[k] for r in rows],[50,95]),'mm',np.percentile([x for e in err for x in e.values()],[50,95,100]))
