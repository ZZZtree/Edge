from pathlib import Path
from collections import Counter
import json
from statistics import mean
from brain.rank import train,evaluate
from motion.execute import verified
root=Path(__file__).parent/'results'
def read(name):return list(map(json.loads,(root/(name+'.jsonl')).read_text(encoding='utf8').splitlines()))
rows=read('phase_run')
requests=read('phase_calls')
assert len(rows)==len(set(r['idx'] for r in rows))==36
for r in rows:
 seen=set()
 for t in r['steps']:
  assert t not in seen and set(r['dag'][t])<=seen
  seen.add(t)
 assert seen==set(r['dag'])
 assert r['ok']==verified(r.get('result'))
 calls=[a for a in requests if a['case']==r['idx']]
 assert len(calls)==sum(t.startswith('plan') for t in seen)
 assert all(c['status']=='ready' for c in calls)
 if len(calls)>1:
  assert 'failure:'+str(r['idx']) in calls[1]['user']
def stats(group):
 return dict(n=len(group),direct=sum(r.get('direct',False) for r in group),ok=sum(r['ok'] for r in group),executed=sum('execute' in r['steps'] for r in group),second=sum('plan1' in r['steps'] for r in group),rescued=sum(r['ok'] and not r['direct'] for r in group),lost=sum(r.get('direct',False) and not r['ok'] for r in group))
data=read('frozen/paired')
audit=train(data)
test=[r for r in data if r['i']>=16]
audit['test_fixed_B']=evaluate(test,[[0.,1.],[0.,0.],[0.,0.],[0.,0.]])
audit['test_shadow']=evaluate(test,audit['shadow'])
result=dict(all=stats(rows),vertical=stats([r for r in rows if r['pose'][1]]),horizontal=stats([r for r in rows if not r['pose'][1]]),linked=sum(r.get('linked',False) for r in rows),calls=len(requests),history=sum(json.loads(c['user'])['history']!=None for c in requests if c['level']==6),first=Counter(c['raw'] for c in requests if c['level']==6),repeat_guard=sum(any(t[0]=='guard' for t in r['events']) for r in rows),model_ms=round(mean(c['ms'] for c in requests)),training=audit)
print(result)
(root/'phase_metrics.json').write_text(json.dumps(result,indent=2))

