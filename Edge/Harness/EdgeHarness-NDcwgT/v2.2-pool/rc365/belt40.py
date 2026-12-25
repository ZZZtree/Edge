from predict40 import *
import random
def request(label,idx):
 a=ask(label,idx)
 a['finish']=now()
 return a
def trial(ahead,change,rep):
 rng=random.Random(142+rep)
 changed=set(rng.sample(range(12),5)) if change else set()
 names=['红槽','绿槽','蓝槽']
 events=[(rng.randrange(3),rng.choice([6,9,12])) for i in range(12)]
 rows=[];pending={};meter=Meter()
 with ThreadPoolExecutor(1) as pool:
  t=now()
  for tick in range(12*24):
   time.sleep(max(0,t+tick/30-now()))
   i,j=divmod(tick,24)
   original,rev=events[i]
   # synthetic 800x540 RGB, 30 Hz, 20 pixels per frame
   frame=np.zeros((540,800,3),np.uint8)
   loc=40+j*20
   frame[230:280,loc:loc+48,original]=255
   col=frame[250].argmax()
   measured=col//3
   color=col%3
   if j==0:
    row=dict(i=i,changed=i in changed,revision=rev,original=names[color],obsolete=None,cancelled=False)
    rows.append(row)
    if ahead:pending[i]=pool.submit(request,names[color],i)
   if j==rev and i in changed and ahead:
    old=pending[i];row['cancelled']=old.cancel()
    if not row['cancelled']:row['obsolete']=old
    pending[i]=pool.submit(request,names[(color+1)%3],i+100)
   if measured==340:
    name=names[(color+int(i in changed))%3]
    row['target']=name;row['release']=t+tick/30;row['observed']=now()
    if not ahead:pending[i]=pool.submit(request,name,i+100*int(i in changed))
  for r in rows:
   pred=pending[r['i']].result();r['prediction']=pred
   r['obsolete']=r['obsolete'].result() if r['obsolete'] else None
   r['wait_ms']=max(0,1000*(max(pred['finish'],r['observed'])-r['release']))
   r['match']=pred['raw']==r['target']
   r['ok']=r['match'] and r['wait_ms']<=200
  wall=now()-t
 save(dict(scene='interrupt' if change else 'belt',rep=rep,ahead=ahead,wall=wall,rss=meter.end(),passed=sum(r['ok'] for r in rows),correct=sum(r['match'] for r in rows),waste=sum(r['obsolete']['ms'] for r in rows if r['obsolete']),gap=np.mean([r['wait_ms'] for r in rows]),rows=rows))
ask('红槽',0)
for rep in range(2):
 for change in [sys.argv[1]=='interrupt']:
  for ahead in ([0,1] if rep==0 else [1,0]):trial(ahead,change,rep)
