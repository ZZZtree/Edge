"""Run from a background process, never inside Engine.cv or the motion thread."""
from reviewer import *
import sys
C=Path(os.environ['C'])
box=Outbox(C/'outbox')
def pump():
 with box.db() as db:rows=list(db.execute("select id,body from episode where status='pending'"))
 for key,b in rows:
  x=json.loads(b)
  if x['route'] not in ('teacher_review','audit'):continue
  try:print(key,review(box.path,key,images='--images' in sys.argv),flush=True)
  except Exception as exc:print(key,type(exc).__name__,flush=True)
if __name__=='__main__':
 while True:
  pump()
  if '--loop' not in sys.argv:break
  time.sleep(30)
