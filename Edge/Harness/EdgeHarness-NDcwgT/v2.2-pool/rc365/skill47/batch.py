from multiprocessing import get_context
from physics import trial,rows,out
def work(a):return trial(*a)
if __name__=='__main__':
 jobs=[]
 for r in rows('plans.jsonl'):
  if r['level']==6:
   jobs.append((r['case'],6,r['raw'],r['expected']))
   jobs.append((r['case'],6,r['expected'],r['expected']))
 for c,ab in enumerate(['AB','BA','CD','DC']):jobs.append((c,2,'0'*20,ab))
 for r in rows('second.jsonl'):
  l=r['level']
  if l<3:continue
  code=r['raw'][1:]
  if l==3:code*=5
  if l<5:code=''.join('0'+d*3 for d in code)
  jobs.append((r['case'],l,code,r['expected']))
 with get_context('fork').Pool(8) as pool,(out/'batch.jsonl').open('w') as f:
  import json
  for a in pool.imap_unordered(work,jobs):
   print(json.dumps(a,ensure_ascii=False),file=f,flush=True)
   print(a,flush=True)
