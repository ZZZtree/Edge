from pathlib import Path
import sys,json
from brain.agent import Session,choose
from motion.execute import evaluate,verified
from robots.marvin import adapter
from edgeharness import backend as engine
dir13=Path.home()/'MotionRuntime/grasp13'
sys.path.insert(0,str(dir13))
import sim
out=Path(__file__).parent/'results'
memory=Session(out/'experience.sqlite')
baseline={r['idx']:r for r in sim.rows('runs')}
views=json.loads((out/'views.json').read_text())['records']
try:
 with (out/'episodes.jsonl').open('w') as f:
  for i in [1,3,4,13]:
   c,models=sim.shapes(i)
   for pose in sim.poses(i,c):
    idx=i*6+pose[0];b=baseline[idx];v=next(r for r in views if r['i']==i and r['g']==pose[0])
    hands=[sim.prepare(i,c,m,pose) for m in models]
    skills=['pinch','side_grasp']
    old=[evaluate(sim,adapter,hands[j],b['v'],skills[j],False) for j in range(2)]
    assert all(r['status']==b['rr'][j]['direct']['status'] and abs(r['z']-b['rr'][j]['direct']['z'])<.01 for j,r in enumerate(old))
    memory.version+=1
    memory.graph={}
    root=memory.add('observe')
    result=None;steps=[];feedback=''
    for step in range(2):
     ans=choose(engine.ask,idx,b['name'],v['height'],feedback)
     assert ans in ('A','B')
     j=int(ans=='A');skill=skills[j]
     if steps and steps[0]['skill']==skill:break
     root=memory.add('preview:'+skill,[root])
     pre=evaluate(sim,adapter,hands[j],v,skill,True)
     steps.append(dict(skill=skill,preview=pre))
     if pre['pass0'] and memory.valid(root):
      root=memory.add('execute:'+skill,[root])
      result=evaluate(sim,adapter,hands[j],v,skill,False)
      memory.add('verify',[root]);break
     feedback=f'上次选{ans}预演未通过，结果{pre["status"]}。请选择另一种手势。'
    rec=dict(idx=idx,name=b['name'],g=pose[0],obs=v['xyz'],steps=steps,graph=memory.graph,result=result,ok=verified(result),regression=[x['status'] for x in old])
    memory.remember(idx,rec)
    print(json.dumps(rec,ensure_ascii=False),file=f,flush=True)
finally:
 engine.f.close();engine.s.close();engine.x.close()
 memory.db.close()
