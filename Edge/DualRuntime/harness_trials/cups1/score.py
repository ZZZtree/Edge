from cups import *
import csv,collections
def read(k):return [json.loads(l) for l in open(C/(k+'.jsonl'))]
games=read('games');models={};rows=[]
for k in 'ABDUT':
 for o,x in zip(read(k),games):
  assert (o['j'],o['group'])==(x['j'],x['group'])
  i=o['idx']-1;n=x['n'];key=(n,x['kind'])
  if key not in models:models[key]=model(*key)
  off=(x['pixels'][i]-191.5)*.76*2*np.tan(np.deg2rad(19))/256-slots(n)[i,0] if i>=0 else 0
  h=pick(models[key],n,i,x['correct']-1,off) if i>=0 else [0]*(n+1)
  ok=i>=0 and h[x['correct']-1]>80 and max(h[:i]+h[i+1:-1])<5 and abs(h[-1]-13)<3
  rows.append(dict(**o,initial=x['start'],seen=x['seen'],order=x['order'],correct=x['correct'],track=x['order'].index(x['seen'])+1,heights=h,success=int(ok),lost=x['lost']))
 with open(C/'scores.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 print(k,[(g,sum(r['success'] for r in rows if r['mode']==k and r['group']==g)) for g in ['3cup','5cup','box','fast']],collections.Counter(r['raw'] for r in rows if r['mode']==k))
