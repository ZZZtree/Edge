import json,numpy as np
rows=list(map(json.loads,open('pose_eval.jsonl')))[1:]
for group in [rows[:27],rows[27:],rows]:
 print('group',len(group))
 for m in ['marked','raw','f2g','fused']:
    a=np.array([r[m] for r in group if r.get(m)])
    print(m,len(a),a.mean(0).round(2),np.median(a,axis=0).round(2),sum(a[:,0]<15),sum((a[:,0]<15)&(a[:,1]<10)))
for key in ['ms','shape_ms','reuse_ms','capture_ms']:
 a=[r[key] for r in rows if key in r];print(key,len(a),np.percentile(a,[50,95]))
print('accepted',sum(bool(r.get('accepted')) for r in rows))
for f in ['actions_raw.jsonl','memory.jsonl']:
 a=list(map(json.loads,open(f)))
 if a:
    for k in list(a[0])[3:]:print(k,len(a),[x['n'] for x in a if x[k][0]])
