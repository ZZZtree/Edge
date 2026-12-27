from cups import *
import csv
rows=[r for fname in ['scores.csv','more.csv'] for r in csv.DictReader(open(C/fname))]
for r in rows:r['demo']=int(r['initial']=='2' and r['order']=='[3, 1, 2]')
with open(C/'all.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
for k in 'ABDMNUT':
 a=[r for r in rows if r['mode']==k and r['lost']=='False' and not r['demo']]
 print(k,len(a),sum(int(r['success']) for r in a),[sum(int(r['success']) for r in a if r['group']==g) for g in ['3cup','5cup','box','fast']],round(np.median([float(r['ms']) for r in a[1:]]),1))
 assert all((r['idx']==r['correct'])==bool(int(r['success'])) for r in a)
