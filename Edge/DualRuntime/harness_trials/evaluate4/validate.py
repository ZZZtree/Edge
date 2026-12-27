from learn import *
import csv
results=[]
for seed in (301,302,303,304):
 for case in ('clean','miss','drop','fake','blind','stall','blocked','stale'):
  ref,vs,label=sample(seed,case if case in ('clean','miss','drop') else 'clean')
  if case=='fake':
   ref,wrong,label=sample(seed,'miss')
   wrong[-1][0][300:380,40:155]=vs[-1][0][300:380,40:155]
   vs=wrong
  if case=='blocked':vs[-1][0][300:380,40:155]=85
  if case=='blind':vs[-1]=[np.zeros_like(im) for im in vs[-1]]
  m=Monitor(C/'testqueue',case+str(seed),'test',C/'weights.json',audit_rate=0)
  def obs(stage,v,t):return m.observe('p00',stage,v,ref,435,1,[],t)
  obs('lift',vs[0],1);obs('carry',vs[1],2)
  if case=='stall':
   obs('carry',vs[1],3);event=obs('carry',vs[1],4)
  else:
   event=obs('done',vs[2],2 if case=='stale' else 3)
   if event['status']=='RUNNING':event=obs('verify',vs[2],4)
  pred=max(event['model'],key=event['model'].get) if event.get('model') else ''
  results.append(dict(seed=seed,case=case,label=label,pred=pred,status=event['status'],reason=event['reason'],ms=event['ms']))
with open(C/'validation.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=results[0]);w.writeheader();w.writerows(results)
for k in set(r['case'] for r in results):
 print(k,[(r['status'],r['reason'],r['pred']) for r in results if r['case']==k])
