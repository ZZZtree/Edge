from cups import *
import csv
games={(x['group'],x['j']):x for x in map(json.loads,open(C/'games.jsonl'))}
rows=[];models={};cache={}
for o in map(json.loads,open(C/'answers.jsonl')):
 key=o['group'],o['j'];i=o['decision']-1;heights=[]
 ok=(i+1==o['expected'])
 if key in games and i>=0:
  x=games[key];n=x['n'];k=n,x['kind']
  if k not in models:models[k]=model(*k)
  if (key,i) not in cache:
   off=(x['pixels'][i]-191.5)*.76*2*np.tan(np.deg2rad(19))/256-slots(n)[i,0]
   cache[key,i]=pick(models[k],n,i,x['correct']-1,off)
  heights=cache[key,i]
  ok=ok and heights[x['correct']-1]>80 and max(heights[:i]+heights[i+1:-1])<5 and abs(heights[-1]-13)<3
 rows.append(dict(**o,success=int(ok),heights=heights))
assert len(rows)==209,len(rows)
with open(C/'scores.csv','w',encoding='utf-8-sig') as f:
 w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
for g in dict.fromkeys(r['group'] for r in rows):
 print(g,[(k,sum(r['success'] for r in rows if r['mode']==k and r['group']==g)) for k in dict.fromkeys(r['mode'] for r in rows if r['group']==g)])
print('physical picks',len(cache))
