import sys,numpy as np,json,collections
from pathlib import Path
for stem in sys.argv[1:]:
 groups=collections.defaultdict(list)
 for line in open(stem+'.jsonl'):
  r=json.loads(line);groups[(r['interval'],r['mode'])].append(r)
 for (period,m),rows in sorted(groups.items()):
  v=sum([r['vs'] for r in rows],[]);q=sum([r['qs']for r in rows],[])
  a=np.array([x['age']for x in v])
  print(stem,period,m,len(rows),'on',sum(a<=period),len(a),'age50,95,99',np.round(np.percentile(a,[50,95,99]),2),'planner avg,p95,ttft',np.round([np.mean([x['ms']for x in q]),np.percentile([x['ms']for x in q],95),np.mean([x['ttft']for x in q])],2),'yields',sum(x['yields']for x in q),'vsame',sum(x['same']for x in v),'answers',collections.Counter(x['answer']for x in q),'lease',np.sum([r['stats'][1:3]for r in rows],0),'live',max(r['stats'][-1]for r in rows))
  print('rounds',[(sum(z['age']<=period for z in r['vs']),round(np.percentile([z['age']for z in r['vs']],95),1),round(r['elapsed'])) for r in rows])
