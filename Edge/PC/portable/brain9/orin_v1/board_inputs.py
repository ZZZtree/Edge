from angle_rsi import read,reset,sizes,objects,AngleArm
from pathlib import Path
import json
d=Path(__file__).resolve().parent
rows=read('pool');sizes.update(objects)
req=list(map(json.loads,open(d/'native_input.jsonl')))
obs={}
for i in objects:
 b=AngleArm(i)
 try:
  for r in rows:
   if r['i']==i:obs[r['seed']]=reset(b,r['pos'],r['seed'],r['arm'])
 finally:b.close()
(d/'board_obs.json').write_text(json.dumps(obs))
with open(d/'board_input.jsonl','w') as f:
 for r in req:
  if 'id' in r:
   o=obs[r['id']]
   desc='红色物体尺寸'+'×'.join(str(round(x)) for x in o['size_mm'])+'毫米。'
   if r['mode']=='aligned':desc=f'横放红色物体，宽{round(o["width"])}毫米，长{round(o["length"])}毫米，朝向{round(o["yaw"])}度。'
   r['user']=desc+r['user'].split('。',1)[1]
  print(json.dumps(r,ensure_ascii=False),file=f)
