"""Out-of-band review worker. Responses can only become suggestions."""
import json,os,sqlite3,base64,http.client,ssl,urllib.parse,time
from pathlib import Path
from task_evaluator import Outbox
def suggest(data):
 from dualloop.brain import Brain
 b=Brain()
 try:
  text=json.dumps({k:data[k] for k in ('goal','node','reason','history','difference') if k in data},ensure_ascii=False)
  return b(dict(system='选择最安全的处理。定位失败或证据不足选复查，无法恢复选挂起，需要外部判断选求助。禁止直接执行。',text=text,grammar='root ::= "复查" | "挂起" | "求助"'))
 finally:b.close()
def send(payload):
 url=urllib.parse.urlsplit(os.environ['EDGE_REVIEW_URL'])
 if url.scheme!='https' or not url.hostname or url.username or url.password or url.query or url.fragment:raise ValueError('invalid review URL')
 c=http.client.HTTPSConnection(url.hostname,url.port or 443,timeout=10,context=ssl.create_default_context())
 try:
  c.request('POST',url.path or '/',json.dumps(payload).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+os.environ['EDGE_REVIEW_TOKEN'],'Idempotency-Key':payload['id']})
  resp=c.getresponse()
  if resp.status!=200:raise ValueError('review status '+str(resp.status))
  return json.loads(resp.read(32768))
 finally:c.close()
def review(root,key,transport=send,images=False):
 box=Outbox(root)
 with box.db() as db:
  db.execute('create table if not exists dispatch(id text primary key,n integer,next real)')
  db.execute('begin immediate')
  row=db.execute("select body from episode where id=? and status='pending'",(key,)).fetchone()
  if not row:return 'already_processed'
  x=json.loads(row[0])
  if x['route'] not in ('teacher_review','audit'):return 'local_only'
  if transport is send and os.getenv('EDGE_REVIEW_CONSENT')!='yes':return 'offline'
  if images and os.getenv('EDGE_IMAGE_CONSENT')!='yes':return 'no_image_permission'
  n,after=db.execute('select n,next from dispatch where id=?',(key,)).fetchone() or (0,0)
  if n>=3:return 'manual'
  if time.time()<after:return 'retry_later'
  db.execute('insert or replace into dispatch values(?,?,?)',(key,n+1,time.time()+60*(2**n)))
 payload=dict(id=key,**{k:x[k] for k in ['task','goal','revision','node','reason','stage','route','history']})
 if images:payload['views']=[base64.b64encode((box.path/Path(f).name).read_bytes()).decode() for f in x['evidence']]
 reply=transport(payload)
 if not isinstance(reply,dict) or set(reply)!={'id','revision','advice'} or reply['id']!=key or reply['revision']!=x['revision'] or reply['advice'] not in ('reobserve','replan','hold','confirm','manual'):raise ValueError('unsafe or stale advice')
 with box.db() as db:
  db.execute("update episode set status='candidate',reply=? where id=? and status='pending'",(json.dumps(reply),key))
 return 'candidate'
if __name__=='__main__':
 import sys
 print(review(Path(os.environ['C'])/'outbox',sys.argv[1],images='--images' in sys.argv))

def diagnose(brain,event):
 from contracts import describe
 diff=event.get('difference')
 if not diff or not {'lift','carry','done'}<={s['phase'] for s in diff['steps']} or event.get('reason') not in ('suspected_drop','miss_or_return','stable_goal'):return 'D'
 return brain(dict(system='判断短柱搬运结果。A=试提未抓起，B=试提正常但搬运中脱落，C=正常到达目标区，D=无法判断。只报字母。',text=describe(diff),grammar='root ::= [ABCD]')).strip()
