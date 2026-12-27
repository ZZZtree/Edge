import os,json,sqlite3,tempfile
from pathlib import Path
from reviewer import *
C=Path(os.environ['C'])
box=Outbox(C/'outbox')
rows=[(k,json.loads(v)) for k,v in box.db().execute('select id,body from episode')]
key,data=next((k,x) for k,x in rows if x['route']=='teacher_review' and x['task']=='persist-301')
print('offline',review(box.path,key))
print('qwen',suggest(data),flush=True)
for bad in ('none','stale','command','network'):
 with tempfile.TemporaryDirectory() as t:
  k=Outbox(t).put(data,[])
  def fake(p):
   if bad=='network':raise TimeoutError()
   return dict(id=p['id'],revision=p['revision']+int(bad=='stale'),advice='move' if bad=='command' else 'hold')
  try:
   assert review(t,k,fake)=='candidate' and bad=='none'
   assert review(t,k,fake)=='already_processed'
  except (TimeoutError,ValueError):
   assert bad!='none' and review(t,k,fake)=='retry_later'
  print(bad,'ok')
