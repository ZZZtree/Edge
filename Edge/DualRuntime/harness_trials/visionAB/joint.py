import json,numpy as np
groups=json.load(open('metrics.json'))
for m,rs in groups.items():
 def check(r):
  if r['truth']=='N':return r['ans']=='N'
  return r['correct'] and r['err']!=None and r['err']<15
 def consistent(r):
  if r['ans']=='N':return True
  s,x,y=r['ans'].split()
  return s==('L' if int(x)<500 else 'R')
 print(m,'joint incl absent',sum(map(check,rs)),'joint positive',sum(check(r) for r in rs if r['truth']!='N'),'self contradictions',sum(not consistent(r) for r in rs),'by x + absent',sum((r['ans']=='N' and r['truth']=='N') or (r['err']!=None and r['err']<15 and ('L' if int(r['ans'].split()[1])<500 else 'R')==r['truth'])for r in rs))
 for ref in ['head','rgb']:
  if ref not in groups:continue
  a=np.array([x['ms']for x in rs]);b=np.array([x['ms']for x in groups[ref]])
  if len(a)==len(b):print(ref,round(b.mean()/a.mean(),3),round(100*(1-a.mean()/b.mean()),2))
