import ast
import csv,json
from pathlib import Path
C=Path(__file__).parent
rows=list(csv.DictReader(open(C/'scores.csv',encoding='utf-8-sig')))
out=[]
for r in rows:
 if r['success']=='1':continue
 reason='lookup' if r['decision']!=r['expected'] else 'lift'
 out.append(dict(task='locate_hidden',condition=r['group'],mode=r['mode'],reason=reason,order=json.loads(r['order']),edges=ast.literal_eval(r['edges']),response=r['raw']))
(C/'review.json').write_text(json.dumps(out,ensure_ascii=False,indent=1))
for k in 'BDUR':
 a=[r for r in rows if r['mode']==k and r['group'] in ['4cup','4box','5box','fast']]
 print(k,len(a),sum(int(r['success']) for r in a),sorted(float(r['ms']) for r in a)[len(a)//2])
