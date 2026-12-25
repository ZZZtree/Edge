from rol import *
P=rows('pre');Q=rows('choice')
assert len(P)==len(Q)==72
with (root/'eval.jsonl').open('w') as f:
 for idx,(b,k) in enumerate(cases()):
  p=P[idx];q=Q[idx]
  assert all(p[x]==k[x] for x in k) and q['idx']==idx
  seq=p['seq']
  passing=[r['j'] for r in seq if not r['stop'] and r['pair'] and 40<=r['z']<=60]
  best=p['rank'][0] if p['rank'] else None
  cut=passing[0] if passing else None
  sel=dict(fixed=0,rule=best,qwen=q['j'],adaptive=cut,conservative=(best if best in passing else None))
  vals={}
  for j in sorted(set([0]+p['rank'])):
   vals[j]=rollout(b,k['i'],j,True)
   if j==0 and k['split']=='original':
    old=next(r for r in rows('truth') if all(r[z]==k[z] for z in ['c','dz','grip']))
    assert old['carry']==(vals[j]['status']=='成功')
  good=[j for j,r in vals.items() if r['status']=='成功']
  k.update(idx=idx,sel=sel,vals=vals,good=good,stopN=(cut+1 if cut!=None else len(seq)))
  print(json.dumps(k,ensure_ascii=False),file=f,flush=True)
  print(idx,good,best,q['j'],cut,flush=True)
