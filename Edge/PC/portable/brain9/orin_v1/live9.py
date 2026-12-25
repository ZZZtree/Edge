"""Orin MuJoCo-only runner. From portable, use robot_bus/env.sh plus overlay."""
from server9 import serve,work
from angle_rsi import AngleArm,objects,sizes,read,reset,attempt,suggest,configure
from brain_stack import match,decode
import json,time
def test(b,o,r,hand,policy,hist):
 t=time.monotonic()
 vlist=[[0]*6]
 if policy=='fixed':
  vlist.extend([[0,0,0,s*4,s*3,s*1.5] for s in (-1,1)])
 else:vlist.extend(x[3] for x in suggest(o,hist))
 tr=[]
 ret=dict(trace=tr,hand=hand,ok=False,committed=False)
 for v in vlist:
  q=attempt(b,o,v,hand=hand)
  assert q['code']=='PD'+hand+'LXH'
  tr.append(dict(v=list(v),reason=q['reason'],ms=q['ms']))
  ret['reason']=q['reason']
  if q['accept']:
   a=attempt(b,o,v,True,hand=hand)
   assert a['code']==q['code']
   ret.update(actual=a,committed=True,ok=a['accept'] and a['audit_ok'],reason=a['reason'] if a['audit_ok'] or not a['accept'] else 'audit_failed')
   break
  if q['reason']=='target_changed':break
 ret['motion_ms']=1000*(time.monotonic()-t)
 return ret
def run(name,ask):
 plans={r['id']:r for r in map(json.loads,open(work/'aligned.jsonl'))}
 rows=read('pool')
 sizes.update(objects)
 ask(next(iter(plans.values())))
 with open(work/('live_'+name+'.jsonl'),'w') as f:
  for i in objects:
   hist=[r for r in rows if r['i']!=i]
   assert len(hist)==30
   b=AngleArm(i)
   try:
    for r in rows:
     if r['i']!=i:continue
     def sense():return reset(b,r['pos'],r['seed'],r['arm'])
     o=sense()
     req=plans[r['seed']].copy()
     req['user']=f'横放红色物体，宽{round(o["width"])}毫米，长{round(o["length"])}毫米，朝向{round(o["yaw"])}度。'+req['user'].split('。',1)[1]
     ans=ask(req)
     code=decode(ans['pred'])
     row=dict(model=name,i=i,angle=r['pos'][2],o=o,answer=ans,seed=r['seed'],code=code)
     valid=match(code,'X') and (not code.startswith('I') or bool(b.observe(b.d)))
     for p in ['fixed','rsi','geometry']:
      now=sense()
      assert now==o
      if p=='geometry':
       hand=configure(b,now,2)
       row[p]=test(b,now,r,hand,'rsi',hist)
      elif valid:row[p]=test(b,now,r,code.removeprefix('I')[2],p,hist)
      else:row[p]=dict(reason='invalid_plan',committed=False,ok=False,trace=[])
     print(json.dumps(row,ensure_ascii=False,default=int),file=f,flush=True)
   finally:b.close()
if __name__=='__main__':
 for name in ('base','sft'):serve(name,run)
