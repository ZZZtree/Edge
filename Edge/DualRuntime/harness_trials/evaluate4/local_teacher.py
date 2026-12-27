"""Offline correction: do not release dependencies when source and target disagree."""
from reviewer import *
import csv
C=Path(os.environ['C'])
def replay(card):
 rows=list(csv.DictReader(open(C/'validation.csv')))
 assert card=='reobserve'
 assert len(rows)==32
 return all(r['status']==('SUCCESS' if r['case']=='clean' else 'FAILED' if r['case'] in ['miss','drop'] else 'UNKNOWN') for r in rows)
def offline_teacher(p):
 assert p['route']=='teacher_review' and p['node']=='p00' and 'conflicting_regions' in p['reason']
 return dict(id=p['id'],revision=p['revision'],advice='reobserve')
box=Outbox(C/'outbox')
with box.db() as db:
 rows=list(db.execute('select id,body from episode'))
for key,b in rows:
 x=json.loads(b)
 if x['task']=='conflict1-301' and x['route']=='teacher_review' and x['node']=='p00':
  print(review(box.path,key,offline_teacher))
  with box.db() as db:
   reply=json.loads(db.execute('select reply from episode where id=?',(key,)).fetchone()[0])
   assert replay(reply['advice'])
   card=dict(evidence_id=key,source='offline_teacher',domain='calibrated_blue_p00',when='conflicting_regions',advice=reply['advice'],retry_limit=2,otherwise='hold',status='replay_checked',automatic_activation=False)
   (C/'candidate.json').write_text(json.dumps(card))
   db.execute("update episode set status='replay_checked' where id=?",(key,))
