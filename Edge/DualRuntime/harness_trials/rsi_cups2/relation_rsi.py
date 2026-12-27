import csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def approve():
 rows=[r for r in csv.DictReader(open(ROOT/'calibration.csv')) if r['demo']=='0' and r['lost']=='False']
 def score(k):
  a={(r['group'],r['j']):int(r['success']) for r in rows if r['mode']==k}
  assert len(a)>=20
  return a
 base=score('B')
 failures=[dict(group=r['group'],ordinal=r['j'],reason='identity_lookup' if r['track']==r['correct'] else 'tracking') for r in rows if r['mode']=='B' and r['success']=='0']
 (ROOT/'outbox.json').write_text(json.dumps(failures))
 t=json.loads((ROOT/'teacher.json').read_text())
 assert t['schema']==1 and t['goal']=='locate_hidden' and set(t['proposal'])<=set('DMU')
 scores={}
 for k in t['proposal']:
  a=score(k)
  assert a.keys()==base.keys()
  if sum(a.values())>=sum(base.values())+3 and all(a[i]>=base[i] for i in a):
   scores[k]=sum(a.values())
 if not scores: raise ValueError('retain previous revision')
 card=dict(goal=t['goal'],schema=1,revision=1,eligible=scores,chosen=max(scores,key=scores.get),baseline=sum(base.values()),n=len(base))
 tmp=ROOT/'card.tmp';tmp.write_text(json.dumps(card));tmp.replace(ROOT/'card.json')
 print(card)
class Memory:
 def __init__(self):
  self.card=json.loads((ROOT/'card.json').read_text())
 def lookup(self,goal,order,edges,target,valid=True):
  if goal!=self.card['goal'] or self.card['schema']!=1:return None
  if not valid or not order or len(set(order))!=len(order):return None
  graph={}
  for rev,src,rel,dst in edges:
   if src in graph and rev<=graph[src][0]:return None
   graph[src]=(rev,rel,dst)
  path=set()
  while target in graph:
   if target in path:return None
   path.add(target)
   _,rel,target=graph[target]
   if rel not in ('inside','carried_by','covered_by'):return None
  if not path or target not in order:return None
  return self.card['chosen'],target
if __name__=='__main__':approve()
