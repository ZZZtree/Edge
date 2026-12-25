from grasp5 import Trial
from mind5raw import choose
from pathlib import Path
import json,time,sqlite3,sys,os
base=Path(__file__).resolve().parent/'memory5'
base.mkdir(exist_ok=True)
db=sqlite3.connect(base/'memory.sqlite')
db.execute('create table if not exists experience(station text,skill text,episode text primary key,evidence text)')
mode=sys.argv[1]
rig=Trial()
motions={'N':0,'F':220,'B':-220}
def episode(id,settings,station='bench-A'):
 memory=None
 if mode in ('recall','stale','control','after'):
  hit=db.execute('select skill from experience where station=? group by skill order by count(*) desc limit 1',(station,)).fetchone()
  if hit:memory=hit[0]
 rig.reset(*settings)
 t=time.perf_counter();events=[];history=[]
 for step in range(2):
  plan=choose(history if mode!='plain' else [],memory)
  skill=plan['raw']
  if skill not in motions:raise ValueError(plan)
  reason=''
  if history and mode not in ('plain','model'):
   # project requested adjustment on the measured residual, excluding failed actions
   last=history[-1];desired=motions[last['skill']]+last['delta_mm']
   best=min((a for a in motions if a!=last['skill']),key=lambda a:abs(motions[a]-desired))
   if skill==last['skill'] or abs(motions[skill]-desired)>abs(motions[best]-desired)+40:
    reason='failed action or inconsistent direction';skill=best
  physical=rig.attempt(skill)
  events.append(dict(plan=plan,override=reason,physical=physical))
  print(mode,id,step,plan['raw'],skill,physical['ok'],physical['delta_mm'],flush=True)
  if physical['ok']:
   if mode=='learn':
    with db:db.execute('insert or replace into experience values(?,?,?,?)',(station,skill,id,json.dumps(events)))
   break
  history.append(dict(skill=skill,delta_mm=physical['delta_mm']))
 row=dict(mode=mode,id=id,pid=os.getpid(),station=station,settings=settings,memory=memory,events=events,ok=physical['ok'],elapsed=time.perf_counter()-t)
 with (base/(mode+'.jsonl')).open('a') as f:print(json.dumps(row,ensure_ascii=False),file=f)
if mode=='model':episode('train',(-.23,.16,0,1.4));sys.exit(0)
if mode=='learn':episode('train',(-.23,.16,0,1.4))
elif mode=='stale':episode('recalibrated',(0,.16,0,1.4))
elif mode=='after':episode('after_review',(0,.16,0,1.4))
elif mode=='control':episode('new-station',(0,.16,0,1.4),'bench-B')
else:
 for i,settings in enumerate([(-.215,.14,.012,.85),(-.245,.19,-.016,1.1),(-.255,.21,.021,.75)]):episode(str(i),settings)
db.close()
