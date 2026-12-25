from gen_policy import *
from gen_collect import Arm,run_case,novel,sizes,time
def benchmark():
 rules=json.loads((dest/'policy.json').read_text())
 sizes.update(novel)
 with (dest/'timing.jsonl').open('w') as f:
  for phase in ['known','novel']:
   b=None
   try:
    for row in load(phase):
     n=row['pose'][0]
     if n not in (2,5): continue
     if n==2:
      if b:b.close()
      b=Arm(row['i']);b.reset(dict(pose=row['pose']));b.observe(b.d)
     for mode in (['base','rsi'] if n==2 else ['rsi','base']):
      t=time.perf_counter()
      b.reset(dict(pose=row['pose']));b.seed=row['seed']
      from sense3 import detect
      obs=detect(b.capture(b.d),b.seed,.255,True)
      ids=['0'] if not obs or not obs['flat'] else ['0','2','1'] if abs(obs['yaw'])<=45 else ['0','1']
      ids=rank(obs,ids,rules,mode)
      for i,k in enumerate(ids):
       z=run_case(b,row['pose'],row['seed'],int(k))
       if z['accept']:break
      ms=(time.perf_counter()-t)*1000
      print(json.dumps(dict(phase=phase,seed=row['seed'],mode=mode,ms=ms,order=''.join(ids[:i+1]),ok=z['accept'] and z['audit_ok'])),file=f,flush=True)
   finally:
    if b:b.close()
if __name__=='__main__':benchmark()
