from pathlib import Path
import json,numpy as np
for mode in ('lean','track'):
 rows=sum([json.loads(f.read_text()) for f in Path('.').glob('val_d*'+mode+'.json')],[])
 if rows:
  t=np.array([g['ms'] for g in rows])
  print(mode,len(rows),t.mean(0),np.percentile(t[:,-1],[50,95,99]),sum(g['refresh'] for g in rows))
