"""Run inside portable with python -m brain9.deploy_sim base (or sft)."""
from pathlib import Path
import json,sys,time
from concurrent.futures import ProcessPoolExecutor
from angle_rsi import AngleArm,objects,sizes,read,reset,attempt,suggest
from brain_stack import decode,match
d=Path('brain9')
def load(n):return list(map(json.loads,(d/n).open(encoding='utf8')))
def worker(args):
 model,i=args
 sizes.update(objects)
 rows=read("pool")
 hist=[x for x in rows if x['i']!=i]
 aligned=model.startswith('aligned_')
 modes=['aligned'] if aligned else ['original','width']
 requests=load('aligned.jsonl' if aligned else 'requests.jsonl')
 predictions=load((model if aligned else 'sim_'+model)+'.jsonl')
 assert len(requests)==len(predictions)==36*len(modes) and all(all(z[k]==v for k,v in r.items()) for r,z in zip(requests,predictions))
 index={(x['id'],x['mode']):x for x in predictions}
 assert len(index)==36*len(modes) and len(hist)==30
 b=AngleArm(i)
 try:
  with (d/f'run_{model}_{i}.jsonl').open('w',encoding='utf8') as f:
   for r in rows:
    if r['i']!=i:continue
    for mode in modes:
     pred=index[r['seed'],mode]
     code=decode(pred['pred'])
     for policy in ['fixed','rsi']:
      o=reset(b,r['pos'],r['seed'],r['arm'])
      assert o==r['o']
      rec=dict(model=model,mode=mode,policy=policy,seed=r['seed'],i=i,angle=r['pos'][2],width=o['width'],pred=pred['pred'],code=code,infer_ms=pred['ms'],ok=False,trace=[],committed=False)
      start=time.perf_counter()
      if not match(code,'X'):
       rec['reason']='invalid_plan'
      elif code.startswith('I') and not b.observe(b.d):
       rec['reason']='lost'
      else:
       hand=code.removeprefix('I')[2]
       rec['hand']=hand
       # Hold the three-preview budget constant. Fixed offsets match the straight family.
       extra=[x[3] for x in suggest(o,hist)] if policy=='rsi' else [[0,0,0,s*4,s*3,s*1.5] for s in [-1,1]]
       for v in [[0]*6]+extra:
        z=attempt(b,o,v,hand=hand)
        assert z['code']==code.removeprefix('I')
        rec['trace'].append(dict(v=list(v),reason=z['reason'],ms=z['ms']))
        rec['reason']=z['reason']
        if z['accept']:
         a=attempt(b,o,v,True,hand=hand)
         assert a['code']==z['code']
         rec.update(committed=True,ok=a['accept'] and a['audit_ok'],actual=a,reason=a['reason'] if a['audit_ok'] or not a['accept'] else 'audit_failed')
         break
        if z['reason']=='target_changed':break
      rec['motion_ms']=1000*(time.perf_counter()-start)
      print(json.dumps(rec,ensure_ascii=False,default=int),file=f,flush=True)
 finally:b.close()
if __name__=='__main__':
 with ProcessPoolExecutor(4) as pool:
  list(pool.map(worker,[(m,i) for m in sys.argv[1:] for i in objects]))
 print('complete')
