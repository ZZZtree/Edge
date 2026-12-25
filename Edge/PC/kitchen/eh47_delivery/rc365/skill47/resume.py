from multiprocessing import get_context
from physics import trial,rows,out
def work(a):return trial(*a)
if __name__=='__main__':
 jobs=[]
 for c,ab in enumerate(['AB','BA','CD','DC']):jobs.append((c,2,'0'*20,ab))
 for r in rows('second.jsonl'):
  l=r['level']
  if l<3:continue
  code=r['raw'][1:]
  if l==3:code*=5
  if l<5:code=''.join('0'+d*3 for d in code)
  jobs.append((r['case'],l,code,r['expected']))
 import json
 path=out/'resume.jsonl'
 done={(r['case'],r['code']) for r in rows(path.name)} if path.exists() else set()
 (out/'design.json').write_text(json.dumps(jobs))
 todo=[]
 for job in jobs:
  key=job[0],job[2]
  if key not in done:
   done.add(key);todo.append(job)
 with get_context('fork').Pool(2) as pool,path.open('a') as f:
  import json
  for a in pool.imap_unordered(work,todo):
   print(json.dumps(a,ensure_ascii=False),file=f,flush=True)
   print(a,flush=True)
