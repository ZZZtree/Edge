from pathlib import Path
import json,statistics
d=Path(__file__).parent/'runs/20261220-skill48'
def rows(n):return [json.loads(a) for a in (d/(n+'.jsonl')).read_text(encoding='utf8').splitlines()]
for n in ['gesture','objects','poses','guarded_steps','holdout']:
 a=rows(n)
 for l in sorted(set(v['level'] for v in a)):
  q=[v for v in a if v['level']==l]
  if n=='poses':print(l,[v['case'] for v in q if v['check']],round(max(v['err'] for v in q),3))
  else:print(n,l,len(q),statistics.median(v['ms'] for v in q))
q=sorted(rows('holdout'),key=lambda v:v['case'])
assert len(q)==18 and len(rows('poses'))==32
print(sum(v['raw']==v['expected'] for v in q))
for i in range(0,18,3):print(q[i]['expected'],[v['raw'] for v in q[i:i+3]])
print('guarded',[(v['case'],v['ok'],v['expected']==v['chosen']) for v in rows('guarded')])

