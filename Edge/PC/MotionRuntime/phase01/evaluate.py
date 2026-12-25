import json,re,statistics
from pathlib import Path
base=Path(__file__).parent/'results'
def rows(n):return list(map(json.loads,(base/(n+'.jsonl')).read_text(encoding='utf8').splitlines()))
for l in range(3):
 a=[r for r in rows('reach') if r['level']==l]
 print('reach',l,len(a),sum(r['settled'][1]<=2 for r in a),max(r['arrival'][1] for r in a),max(r['settled'][1] for r in a),statistics.median(r['settled'][1] for r in a))
for n in ['drawer','correct']:
 for r in rows(n):
  if r['stage'].endswith(('hold','verify','settle')):print(n,r['stage'],r['samples'][-1])
for l in range(1,6):
 res=[]
 for r in rows('reason' if l<4 else 'alt'):
  if r['level']!=l:continue
  a=r['raw'];e=r['expected']
  if l in [1,2]:a=list(map(int,a.split()))
  if l==4:a=[0 if w=='不动' else int(w[1:])*(1 if w[0] in '右前上' else -1) for w in a.split()]
  if l==5:
   x=int(re.search('[0-9]+',r['user'])[0]);e=x+(0 if e=='保持' else int(e[1:])*(1 if e[0]=='拉' else -1));a=int(a)
  res.append(a==e)
  if a!=e:print('miss',l,r['case'],a,e)
 print('score',l,sum(res),len(res))
 assert len(res)==12
