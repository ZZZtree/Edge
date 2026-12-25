"""Paired simulation: share identical (scene, hand, proposal) physics within a seed."""
from pathlib import Path
import json
from concurrent.futures import ProcessPoolExecutor
from brain_stack import decode,match
from angle_rsi import read,reset,sizes,objects,AngleArm,attempt,suggest,configure
d=Path(__file__).resolve().parent
def load(f):return list(map(json.loads,(d/(f+'.jsonl')).open()))
def run(i):
 req=load('board_input')
 pred={}
 for name in ['base','sft']:
  data=load('native_'+name)[1:]
  assert len(req)==len(data)==138
  for q,r in zip(req,data):
   assert q['user']==r['user'] and q['system']==r['system']
   if 'id' in q:pred[name,q['mode'],q['id']]=r
 rows=read('pool')
 hist=[x for x in rows if x['i']!=i]
 assert len(hist)==30
 obs=json.loads((d/'board_obs.json').read_text())
 sizes.update(objects)
 b=AngleArm(i)
 try:
  with open(d/f'physical_{i}.jsonl','w') as f:
   for r in rows:
    if r['i']!=i:continue
    seed=r['seed']
    def sense():
     o=reset(b,r['pos'],seed,r['arm'])
     assert o==obs[str(seed)]
     return o
    o=sense()
    old_hand=configure(b,o,2)
    seen=bool(b.observe(b.d))
    proposals={'fixed':[[0,0,0,s*4,s*3,s*1.5] for s in (-1,1)],'rsi':[list(x[3]) for x in suggest(o,hist)]}
    cache={}
    def play(hand,policy):
     tr=[]
     ret=dict(hand=hand,trace=tr,ok=False,committed=False)
     for v in [[0]*6]+proposals[policy]:
      key=(hand,tuple(v))
      if key not in cache:
       sense()
       check=attempt(b,o,v,hand=hand)
       assert check['code']=='PD'+hand+'LXH'
       real=attempt(b,o,v,True,hand=hand) if check['accept'] else None
       if real:assert real['code']==check['code']
       cache[key]=(check,real)
      check,real=cache[key]
      tr.append(dict(v=v,reason=check['reason'],ms=check['ms']))
      ret['reason']=check['reason']
      if real:
       ret.update(committed=True,ok=real['accept'] and real['audit_ok'],actual=real,reason=real['reason'] if real['audit_ok'] or not real['accept'] else 'audit_failed')
       break
      if check['reason']=='target_changed':break
     return ret
    runs={}
    for m in ['base','sft']:
     for mode in ['original','aligned']:
      reply=pred[m,mode,seed]
      code=decode(reply['raw'] or '')
      valid=reply['status']=='ready' and match(code,'X') and (not code.startswith('I') or seen)
      for p in proposals:
       runs[m+'_'+mode+'_'+p]=play(code.removeprefix('I')[2],p) if valid else dict(ok=False,committed=False,reason='invalid_plan',trace=[])
    for p in proposals:runs['geometry_'+p]=play(old_hand,p)
    print(json.dumps(dict(i=i,angle=r['pos'][2],seed=seed,o=o,runs=runs,unique_previews=len(cache)),default=int),file=f,flush=True)
 finally:b.close()
if __name__=='__main__':
 with ProcessPoolExecutor(4) as pool:list(pool.map(run,objects))
 print('complete')
