import json,numpy as np,collections
groups=collections.defaultdict(list)
for l in open('answers.jsonl'):
 r=json.loads(l);i=r['i']
 if not i:continue
 d=np.load(f'case{i:02d}.npz');gt=d['truth'];cam=d['cams'][0];ans=r['ans']
 side='N';err=None;pt=None
 if gt.size:
  q=(gt*.001-cam[:3])@cam[3:12].reshape(3,3)
  pt=q[:2]/(-q[2])*[1,-1]*300/np.tan(np.deg2rad(cam[-1]/2))+[480,300]
  side='L' if pt[0]<480 else 'R'
  if ans!='N':
   p=np.array(list(map(int,ans.split()[1:])))*[.96,.60]
   err=float(np.linalg.norm(p-pt))
 groups[r['mode']].append(dict(i=i,truth=side,ans=ans,ms=r['ms'],prep=r['prep'],tok=r['usage']['prompt_tokens'],err=err,correct=ans[0]==side,pt=None if pt is None else pt.tolist()))
for m,rows in groups.items():
 a=np.array([r['ms'] for r in rows]);pos=[r for r in rows if r['truth']!='N']
 print(m,len(rows),'avg med p95 prep tok',np.round([a.mean(),*np.percentile(a,[50,95]),*[np.mean([r[k] for r in rows]) for k in ['prep','tok']]],2),'correct',sum(r['correct']for r in rows),'pos',len(pos),'15px',sum(r['err']!=None and r['err']<15 for r in pos),'false+',sum(r['truth']=='N' and not r['correct'] for r in rows))
json.dump(groups,open('metrics.json','w'),indent=2)
