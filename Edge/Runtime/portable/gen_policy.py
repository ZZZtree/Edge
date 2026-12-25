from pathlib import Path
import json,statistics as st,collections,csv,math
dest=Path('results/brain3/generalize')
def load(phase):
 rows=[json.loads(x) for f in sorted(dest.glob(phase+'_*.jsonl')) for x in f.read_text().splitlines()]
 assert len(rows)==50,(phase,len(rows))
 return rows
def bucket(o):
 if not o or not o['flat']:return 'upright'
 y=o['yaw']
 return ('pinch' if o['width']+2<30 else 'wrap')+('_negative' if y< -8 else '_positive' if y>19 else '_center')
def choice(r):
 return bucket(r['options']['0'].get('sensor'))
def build():
 learn=load('learn');gate=load('gate')
 rules={}
 for key in sorted({choice(r) for r in learn}):
  def totals(rows):
   same=[r['options'] for r in rows if choice(r)==key and '2' in r['options']]
   return [len(same),sum(o['0']['accept'] for o in same),sum(o['2']['accept'] for o in same)]
  n,a,b=totals(learn);m,c,d=totals(gate)
  rules[key]=dict(learn=[n,a,b],gate=[m,c,d],promote=n>=2 and b>a and m>=2 and d>c)
 (dest/'policy.json').write_text(json.dumps(rules,indent=2))
 return rules
def rank(o,ids,rules,mode):
 first=mode=='always' or (mode=='rsi' and rules.get(bucket(o),{}).get('promote',False))
 return (['2']+[k for k in ids if k!='2']) if first and '2' in ids else list(ids)
def play(row,rules,mode):
 opts=row['options'];ids=rank(opts['0'].get('sensor'),list(opts),rules,mode)
 cost=0
 for i,k in enumerate(ids):
  z=opts[k];cost+=z['cost']
  if i==0:first=int(z['accept'] and z['audit_ok'])
  if z['accept']:break
 return dict(first=first,tries=i+1,win=int(z['accept'] and z['audit_ok']),false=int(z['accept'] and not z['audit_ok']),cost=round(cost,2),order=''.join(ids[:i+1]))
if __name__=='__main__':print(build())
