import sqlite3,json,csv,glob,numpy as np,os
from pathlib import Path
os.chdir(Path(__file__).parent)
ms=[];rows=[]
for f in sorted(glob.glob('*/result.json')):
 x=json.load(open(f))
 if '-' not in f and 'evaluations' not in x:continue
 ev=x.get('evaluations',[])
 row=dict(run=f.split('/')[0],seconds=x['wall'],error=x.get('error',''),scores=x.get('scores'),outcomes=[(e['node'],e['reason']) for e in ev if e['status']!='RUNNING'])
 rows.append(row)
 ms.extend(e['ms'] for e in ev if 'ms' in e)
with open('online.csv','w',encoding='utf-8-sig') as o:
 w=csv.DictWriter(o,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
print(len(rows),len(ms),np.percentile(ms,[50,95,99]))
with sqlite3.connect('outbox/review.sqlite') as db:
 data=[dict(id=i,**json.loads(b),review_state=s) for i,b,s in db.execute('select id,body,status from episode')]
 print(len(data),sum(d['route']=='teacher_review' for d in data))
 assert all((Path('outbox')/f).exists() for d in data for f in d['evidence'])
 Path('episodes.json').write_text(json.dumps(data,ensure_ascii=False,indent=1))
