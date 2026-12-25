from grasp5 import Trial
from rig import mj,np
from pathlib import Path
from PIL import Image
import json
out=Path('/dev/shm/memory5_frames');out.mkdir(exist_ok=True)
obj=Trial();k=obj.k;step=k.step;idx=0
with mj.Renderer(k.m,432,640) as render:
 def capture(cmd):
  global idx
  step(cmd)
  if idx%10==0:
   Image.fromarray(k.render(render,1)).save(out/f'{idx//10:04}.jpg',quality=92)
  idx+=1
 k.step=capture
 for mode in ['learn','recall']:
  data=json.loads((Path(__file__).parent/'memory5'/(mode+'.jsonl')).read_text().splitlines()[0])
  obj.reset(*data['settings'])
  for e in data['events']:
   p=e['physical'];actual=obj.attempt(p['skill'])
   print(mode,idx,actual,flush=True)
   assert p['ok']==actual['ok'] and np.allclose(actual['xyz'],p['xyz'],atol=.001)
