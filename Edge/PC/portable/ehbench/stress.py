import subprocess,json
from pathlib import Path
for r in range(3):
 for name in (['full','lean'] if r%2==0 else ['lean','full']):
  p=Path(f'abl/180_{r}_{name}.json')
  if p.exists():continue
  raw=subprocess.check_output(['python3','ablate.py',name,'180','3'])
  assert json.loads(raw)['bg']==540
  p.write_bytes(raw);print(r,name,flush=True)
print('DONE')
