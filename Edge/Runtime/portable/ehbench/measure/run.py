import json,sys,subprocess,random
from pathlib import Path
out=Path("raw");out.mkdir(exist_ok=True)
for r in range(3):
 for hz in (90,180):
  modes='full ahead bg merge prefix cancel budget pin latest'.split() if hz==90 else ['full','latest']
  random.Random(1120+r).shuffle(modes)
  for name in modes:
   p=out/f'{hz}_{r}_{name}.json'
   if p.exists():continue
   raw=subprocess.check_output([sys.executable,'probe.py',name,str(hz),'4'])
   d=json.loads(raw)
   assert d['bg']==720 and len(d['power'])>50 and len(d['chains'])==4
   p.write_bytes(raw);print(r,hz,name,d['on_time'],flush=True)
print('DONE')
