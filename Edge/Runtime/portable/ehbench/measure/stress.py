import json,sys,subprocess
from pathlib import Path
for r in range(3):
 for k in (['latest','full'] if r%2 else ['full','latest']):
  p=Path(f'raw/360_{r}_{k}.json')
  if not p.exists():
   d=subprocess.check_output([sys.executable,'probe.py',k,'360','4'])
   assert json.loads(d)['bg']==720
   p.write_bytes(d)
   print(r,k,flush=True)
print('DONE')
