import csv,json,statistics as st,numpy as np
from pathlib import Path
def read(name):
 with open(name+'.csv',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
cache=read('cache')
def group(r,k):return [a for a in cache if int(a['round'])==r and int(a['policy'])==k]
assert len(cache)==60
for r in range(5):
 for k in range(2):
  a=group(r,k)
  assert [int(x['idx']) for x in a]==list(range(6))
  assert [int(x['token']) for x in a]==[32,33]*3
  assert [int(x['saved']) for x in a]==[0]+[416 if k and r<4 else 0]*5
out={}
for k in range(2):
 a=np.array([[float(x['wall_ms']) for x in group(r,k)] for r in range(5)])
 elapsed=a[:4].sum(axis=1)
 out[str(k)]=dict(rows=a.tolist(),cold=a[:4,0].mean(),warm=a[:4,1:].mean(),total=elapsed.mean(),throughput=6000/elapsed.mean(),miss=a[4].sum())
print(out)
lang,vision,voice,stats=[read('pair/'+x) for x in ('language','frames','voice','runtime')]
def pick(a,k):return [x for x in a if x['trial'][-1]==k]
def delta(a,b,c):return [1000*(float(x[b])-float(x[c])) for x in a]
for k in 'XF':
 q=pick(lang,k);f=pick(vision,k);u=pick(voice,k)
 assert len(q)==6 and len(f)==600 and len(u)==6
 assert all(len(x['tokens'].split(':'))==32 for x in q)
 assert all(x['granted']==x['returned'] for x in pick(stats,k))
 delay=delta(f,'end','due')
 out[k]=dict(vision=np.percentile(delay,99),miss=sum(x>40 for x in delay),first=st.mean(delta(q,'first','sent')),finish=st.mean(delta(q,'end','sent')),asr=st.mean(delta(u,'end','sent')),drain=st.mean([1000*(float(q[i+2]['end'])-float(q[i]['sent'])) for i in (0,3)]),copy=sum(int(row['copied_bytes']) for row in pick(stats,k))/1e6)
for a,key in [(lang,'choice'),(lang,'tokens'),(vision,'label'),(voice,'text')]:
 l,r=[[x[key] for x in pick(a,k)] for k in 'XF']
 print(key,sum(x==y for x,y in zip(l,r)),len(l))
 out[key]=sum(x==y for x,y in zip(l,r))
print(out['X'],out['F'])
Path('metrics.json').write_text(json.dumps(out,indent=2))

