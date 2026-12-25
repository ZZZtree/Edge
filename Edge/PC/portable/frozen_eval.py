from brain.frozen import *
from motion.execute import verified
from pathlib import Path
from statistics import mean
from collections import Counter
out=Path(__file__).parent/'results'/'frozen'
def read(k):return list(map(json.loads,(out/(k+'.jsonl')).read_text(encoding='utf8').splitlines()))
rows=read('paired')
asks=read('asks')
q={(a['level'],a['case']):a['raw'].strip() for a in asks}
assert len(q)==108 and len(rows)==48
def trial(r,p,shift=True):
 b=r['branches']
 return dispatch(p,lambda k:b[k]['pre'],lambda k:b[k]['full'],verified,(0,5,-5) if shift else (0,))
def key(r):return str((r['v']['height']>=60,r['pose'][1]))
dev=rows[:16:4]+rows[1:16:4]
val=rows[2:16:4]+rows[3:16:4]
test=rows[16:]
def policy(r):return q[2,r['idx']]
candidate={}
for k in set(map(key,dev)):
 hits=Counter(t['key'][0] for r in dev if key(r)==k for t in [trial(r,policy(r))] if t['ok'])
 if hits:candidate[k]='AB' if hits.most_common()[0][0]=='A' else 'BA'
def learned(r):return candidate.get(key(r),policy(r))
def score(group,fn):
 ts=[trial(r,fn(r)) for r in group]
 return sum(t['ok'] for t in ts),sum(len(t['trace']) for t in ts)
a,b=score(val,policy),score(val,learned)
accept=b[0]>=a[0] and b[1]<a[1]
print('RSI',candidate,a,b,accept)
print('pilot',*[max(r['err'] for r in group) for group in [read('physics'),rows[:8],rows]])
for level in (1,2,3):print(level,mean(a['ms'] for a in asks if a['level']==level))
details=[]
for r in rows:
 i=r['idx'];p=policy(r);x=q[1,i]
 d=dict(idx=i,name=r['name'],compact=x,rich=p)
 for tag,prog,shift in [('single',x,False),('rich1',p[0],False),('switch',p,False),('hybrid',p,True),('AB','AB',True),('BA','BA',True),('rsi',learned(r) if accept else p,True)]:
  d[tag]=trial(r,prog,shift)
 d['direct']=r['branches'][x+'0']['strict']
 d['any']=any(v['strict'] for v in r['branches'].values())
 details.append(d)
for group in [details,details[16:]]:
 print(len(group),'direct',sum(d['direct'] for d in group),'any',sum(d['any'] for d in group))
 for tag in ['single','rich1','switch','hybrid','AB','BA','rsi']:
  ts=[d[tag] for d in group]
  print(tag,sum(t['ok'] for t in ts),sum(t['key']!=None for t in ts),sum(len(t['trace']) for t in ts),round(mean(sum(u[2] for u in t['trace']) for t in ts)))
print(Counter((d['name'],d['hybrid']['ok']) for d in details if d['hybrid']['ok']))
print(Counter(t['result']['status'] if t['result'] else 'reject' for t in (d['hybrid'] for d in details) if not t['ok']))
(out/'decision.json').write_text(json.dumps(details,ensure_ascii=False),encoding='utf8')
mem=Memory(':memory:')
seqs=[]
for i in range(12):
 dag=graph(i%2,i%4>=2,i%3)
 raw=q[3,i];seq=schedule(dag,raw)
 assert step(mem,str(i),1,raw,dag,lambda _:False)=='retry'
 for c in seq:assert step(mem,str(i),1,raw,dag,lambda _:True)==c
 assert step(mem,str(i),1,raw,dag,None)=='complete'
 seqs.append((raw,seq))
print(seqs,sum(x==y for x,y in seqs))
mem.observe('can',1,[1,2,3])
assert mem.locate('can',1) and not mem.locate('can',2) and not mem.locate('can',1,0)
try:step(mem,'0',0,'',{},None)
except ValueError:pass
else:raise AssertionError
(out/'validation.json').write_text(json.dumps(dict(candidate=candidate,control=a,proposed=b,accept=accept,dag=seqs)),encoding='utf8')

