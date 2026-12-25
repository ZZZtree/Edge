import json,collections,statistics
from pathlib import Path
root=Path(__file__).parent/'results'
def read(k):return list(map(json.loads,(root/(k+'.jsonl')).read_text(encoding='utf8').splitlines()))
for k in ['whole','whole2']:
 rs=read(k);calls=read(k+'_calls')
 assert len(set(r['idx'] for r in rs))==len(rs)==36
 assert len(calls)==sum(len(r['trace']) for r in rs)
 for r in rs:
  assert [c['raw'] for c in calls if c['case']==r['idx']]==[t['raw'] for t in r['trace']]
  if k=='whole2':
   seen=set()
   for node in r['done']:
    assert set(r['dag'][node])<=seen
    seen.add(node)
   assert seen==set(r['dag'])
  if r['ok']:
   x,y,z=r['result']['delta'];assert (x-100)**2+y*y<225.1 and 90<=z<=110
 print(k,len(calls),sum(bool(r['result']) for r in rs),sum(r['ok'] for r in rs),sum(r['ok'] and not r['pose'][1] for r in rs),collections.Counter(c['raw'] for c in calls),round(statistics.mean(c['ms'] for c in calls)),[r['idx'] for r in rs if r['ok']])
 print(collections.Counter(t['preview']['why'].split(':')[0] for r in rs for t in r['trace']))
 print('correction',sum('correction_mm' in (o or {}) for r in rs for t in r['trace'] for o in t['preview'].get('observations',[])))

