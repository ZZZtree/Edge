import json,numpy as np,collections
for name,k in [('paired',24),('pressure',32)]:
 rows=[json.loads(l) for l in open(name+'.jsonl')]
 groups=collections.defaultdict(list)
 for r in rows:
  assert len(r['vs'])==k and len(r['qs'])==2
  groups[r['mode']].append(r)
  if r['mode'].startswith('H'):
   assert r['stats'][0]==r['stats'][1]==r['stats'][2]==2*k+5 and r['stats'][-1]==0
  assert all(v['same'] for v in r['vs'])
  assert [(q['answer'],q['tokens'],q['saved'])for q in r['qs']]==[(q['answer'],q['tokens'],q['saved'])for q in rows[0]['qs']]
 assert len(rows)==(18 if k==24 else 12)
 for mode,group in sorted(groups.items()):
  assert len(group)==3
  v=[x for row in group for x in row['vs']]
  print(name,mode,'frames',len(v),'on-time %',round(np.mean([x['age']<=group[0]['interval'] for x in v])*100,2),'dispatch p50/p95',np.round(np.percentile([x['dispatch']for x in v],[50,95]),2),'mean batch ms',round(np.mean([r['elapsed'] for r in group]),2))
 print('verified:',name)
