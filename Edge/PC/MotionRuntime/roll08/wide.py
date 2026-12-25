from rol import *
moves[:]=[[x,y,0] for x in [0,20,-20,40,-40] for y in [0,20,-20,40,-40]]
with (root/'wide.jsonl').open('w') as f:
 for b,k in cases():
  if k['split']!='original':break
  if k['dz'] or k['i']!=2:continue
  seq=[rollout(b,2,j) for j in range(len(moves))]
  ids=[r['j'] for r in ranking(seq)]
  vals={j:rollout(b,2,j,True) for j in ids}
  good=[moves[j] for j,v in vals.items() if v['status']=='成功']
  k.update(seq=seq,rank=ids,vals=vals,good=good)
  print(json.dumps(k,ensure_ascii=False),file=f,flush=True)
  print(k['item'],ids,good,flush=True)
