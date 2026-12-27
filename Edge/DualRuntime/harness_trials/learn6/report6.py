from models import *
import glob,csv
os.chdir(os.environ['L'])
rows=sum([list(map(json.loads,open('gen'+str(i)))) for i in range(3)],[])
rows+=sum([list(map(json.loads,open('fix'+str(i)))) for i in range(3)],[])
score=joblib.load('aux.pkl')[0]
with open('transfer.csv','w') as f:
 w=csv.writer(f);w.writerow(['group','slot','mode','actual','command','outcome','physics_source','score'])
 for g,i,m,y,a,s,src,z in sorted(rows):
  aa=next(b[4][2] for b in rows if b[:3]==[g,i,'fast'])
  p=score.predict_proba([row(*a[:2],aa,*a)])[0,1]
  w.writerow([g,i,m,y,a,s,src,p])
  if m=='rated' and s!='ok':print('failure',g,i,round(p,3))
for group in ['normal','short','long','box','angle']:
 sub=[r for r in rows if r[0]==group]
 print(group,len(sub),*[sum(r[5]=='ok' for r in sub if r[2]==m) for m in ['fixed','fast','rated']],sum(r[6]=='rated' for r in sub))
with open('chain.csv','w') as f:
 w=csv.writer(f);w.writerow(['run','count','wall','sim','error','repairs','failed'])
 for path in sorted(glob.glob('82*/result.json')):
  d=json.load(open(path));s=d.get('scores',{})
  rec=[path.split('/')[0],sum(int(v[1]) for v in s.values()) if s else None,d['wall'],d['sim'],d.get('error'),len(d.get('repairs',[])),[k for k,v in s.items() if not v[1]]]
  w.writerow(rec);print(*rec)
if os.path.exists('bench'):
 a=list(map(json.loads,open('bench')))
 assert len(a)==200
 for m in ['fast','rated']:
  print(m,np.percentile([t for i,k,r,t,b in a if k==m],[50,95]),np.percentile([r+t for i,k,r,t,b in a if k==m],[50,95]))
 print('same',sum(a[i][4]==a[i+1][4] for i in range(0,len(a),2)))
