from pathlib import Path
import json,sqlite3,sys
from motion.execute import evaluate,verified
from robots.marvin import adapter
from brain.agent import Session
sys.path.insert(0,str(Path.home()/'MotionRuntime/grasp13'))
import sim
out=Path(__file__).parent/'results'
memory=Session(out/'experience.sqlite')
rows=[json.loads(x[0]) for x in memory.db.execute('select log from trials order by rowid desc limit 24')]
assert len({r['idx'] for r in rows})==24
views=json.loads((out/'views.json').read_text())['records']
def view(r):
 return next(v for v in views if v['i']==r['idx']//6 and v['g']==r['g'])
def key(r):
 return r['name']+'@'+str(round(view(r)['height']/10))
policy={key(r):r['steps'][-1]['skill'] for r in rows if r['g'] in (0,3) and r['ok']}
def assess(groups,policy):
 costs=[0,0];scores=[0,0];events=[]
 for r in rows:
  if r['g'] not in groups:continue
  memory.short.append((r['idx'],view(r)['xyz']))
  steps=r['steps']
  skill=policy.get(key(r),steps[0]['skill'])
  changed=skill!=steps[0]['skill']
  live=r['result'];count=len(steps)
  if changed:
   i=r['idx']//6
   c,models=sim.shapes(i)
   h=sim.prepare(i,c,models[int(skill=='side_grasp')],list(sim.poses(i,c))[r['g']])
   pre=evaluate(sim,adapter,h,view(r),skill,True)
   if pre['pass0']:
    live=evaluate(sim,adapter,h,view(r),skill,False);count=1
   else:
    live=r['result'] if steps[0]['preview']['pass0'] else None;count=2
  costs[0]+=len(steps);costs[1]+=count
  scores[0]+=r['ok'];scores[1]+=verified(live)
  events.append([r['idx'],skill,changed,verified(live)])
 return dict(previews=costs,strict=scores,events=events)
val=assess((1,4),policy)
accept=val['strict'][1]>=val['strict'][0] and val['previews'][1]<val['previews'][0]
test=assess((2,5),policy if accept else {})
before=memory.add('old')
memory.version+=1
assert not memory.valid(before)
summary=dict(policy=policy,accept=accept,validation=val,test=test)
print(summary)
(out/'update.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
