import numpy as np,json,os,csv
os.chdir(os.environ['N'])
def read(s):return list(map(json.loads,open(s)))
R=sum([read('results'+str(i)) for i in range(3)],[])
R+=sum([read('f'+str(i)) for i in range(3)],[])
mod=['base','head','multi','pose','rank','guard','fast','fault']
def err(a,y):return np.linalg.norm(np.subtract(a[:2],y[:2]))
def mean(x):return round(float(np.mean(x)),3) if len(x) else None
def pct(x):return np.round(np.percentile(x,[50,95]),3).tolist() if len(x) else None
def ok(r):return r['status']=='ok'
with open('summary.csv','w') as f:
 w=csv.writer(f);w.writerow('seed mode yaw status error_mm yaw_err_deg source render_ms decision_ms simulation_ms'.split())
 for r in R+sum([read('g'+str(i)) for i in range(3)],[]):
  a,y=r['act'],r['y']
  w.writerow([r['seed'],r['mode'],y[2],r['status'],err(a,y) if a else None,abs(a[2]-y[2]) if a else None,r['source'],r['render'],r['decision'],r['physical']])
for s in mod:
 if s=="guard":continue
 rows=[r for r in R if r['mode']==s]
 print(s,len(rows),sum(map(ok,rows)),[r['seed'] for r in rows if not ok(r)],'nodet',sum(not r['act'] for r in rows),'rot',sum(bool(r['act'] and r['act'][2]) for r in rows))
for s in ['rank','fault']:
 rows=[r for r in R if r['mode']==s]
 for k in [1,2]:
  seq=[(r['frames'][k][2],a,p,t) for r in rows for j,a,p,t in r['pred'] if j==k]
  print(s,k,'tp fp fn tn',[sum((y[2]<-160)==u and (p>.5)==v for y,a,p,t in seq) for u,v in [(1,1),(0,1),(1,0),(0,0)]], '3d',mean([np.linalg.norm(np.subtract(y,a)) for y,a,p,t in seq]),'ms',pct([t for y,a,p,t in seq]))
for file in ('bench','extra'):
 if not os.path.exists(file):continue
 d=read(file);print(file,'render',pct([r[2] for r in d]))
 for s in mod[:-1]:
  sub=[(y,a) for i,m,_,t,y,a in d if m==s and a]
  if s=="fast" and file=="extra":continue
  print(s,len(sub),'xy',mean([err(a,y) for y,a in sub]),'<=5',sum(err(a,y)<=5 for y,a in sub),'yaw',mean([abs(a[2]-y[2]) for y,a in sub]),'ms',pct([t for i,m,_,t,y,a in d if m==s]))
q=sum([read('g'+str(i)) for i in range(3)],[])
print('crowded physical',len(q),[r['seed'] for r in q if not ok(r)])
print('n physical',sum(r['source']==r['mode'] and bool(r['act']) for r in R))
if os.path.exists('bench'):
 assert len(R)==117 and len(q)==12 and len(read('bench'))==700
 assert len({(r['seed'],r['mode']) for r in R})==117
