from controller import *
with (root/'audit.jsonl').open('w') as f:
 for b,ym,k in states():
  seq=[]
  for i in [2,1,0]:
   for a in actions:
    r=attempt(b,ym,i,a)
    r.update(i=i,action=a,plan=['二指','三指','五指'][i]+a)
    if r['reason']=='可执行':
     r['verify']=attempt(b,ym,i,a,True)
    seq.append(r)
  print(json.dumps(dict(meta=k,seq=seq),ensure_ascii=False),file=f,flush=True)
  print(k['idx'],k['item'],[r['plan'] for r in seq if 'verify' in r],[r['plan'] for r in seq if r.get('verify',{}).get('status')=='成功'],flush=True)
