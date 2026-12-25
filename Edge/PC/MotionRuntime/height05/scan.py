from scene04 import *
import copy
def rows(name):return [json.loads(s) for s in (root/(name+'.jsonl')).read_text().splitlines()]
def opp(h):return 'tf' in h and bool(set(h)&{'if','mf','rf','lf'})
def test(a,i,ref,rep):
 c=a.c
 a.cross=0;a.peak=[0.,0.,0.]
 pos=a.d.xpos[a.b].copy()
 rec=dict(c=c,item=items[c],grip=ref['grasp']['grip'],dz=rep,old=ref['grasp']['ok'],chosen=ref['chosen'],stages={},lift=False,carry=False)
 def stage(name,ms,delta=(0,0,0),cmd=None,wait=0):
  a.cross=0;t=time.perf_counter();start=a.d.time
  a.move(ms,delta,cmd)
  if wait:a.move(wait)
  elapsed=(time.perf_counter()-t)*1000
  sim=(a.d.time-start)*1000
  assert abs(sim-ms-wait)<.01
  rec['stages'][name]=dict(cross_samples=a.cross,contacts=a.sides,wrist_z=round(float(a.d.qpos[2]*1000),3),wall=round(elapsed,3),sim=round(sim),peak=list(a.peak),touch=a.trace[-1][1],xyz=((a.d.xpos[a.b]-pos)*1000).round(3).tolist())
 def reason():
  return 'hand_table' if a.desk else ('object_table' if a.peak[2]>=4 else '')
 def held():
  hist=a.trace[-41:]
  return bool(min(z for z,h in hist)>=90 and max(z for z,h in hist)<=110 and sum(opp(h) for z,h in hist)>=39)
 stage('down',400,[0,0,102+max(0,width[c]-31.3)*.8-155-width[c]/2+rep])
 if not reason():
  stage('close',500,cmd=vec([[30,50,0,0,0,45],[30,50,50,0,0,45],[30,40,40,40,40,45]][i]),wait=100)
 rec['gate']=reason() or ('pass' if opp(a.trace[-1][1]) else 'no_opposition')
 rec['extra']=rec['gate']=='pass' and a.peak[0]>=4
 if rec['gate']=='pass':
  stage('lift',500,[0,0,100],wait=205)
  rec['lift']=not reason() and held()
  if rec['lift']:
   x0=a.d.xpos[a.b,:2].copy()
   stage('carry',600,[100,0,0],wait=205)
   err=np.linalg.norm((a.d.xpos[a.b,:2]-x0)*1000-[100,0])
   rec['err']=round(float(err),3)
   rec['carry']=bool(not reason() and held() and err<=15 and all(z>=90 for z,h in a.trace[-161:]))
 rec.update(peak=[round(float(p),3) for p in a.peak],table=reason())
 return rec
refs={(r['c'],r['mode']):r for r in rows('trim')}
old={(r['c'],r['grip']):r for r in rows('bench') if r['rep']==0}
with (root/'scan.jsonl').open('w') as f:
 for row in rows('axis'):
  c=row['c'];m=build(c);a=spawn(m,c,starts[c])
  for p in row['path']:
   if 'move' in p:a.move(210,p['move']);a.move(60)
  ref=refs[c,'trim0']
  a.move(220,ref['delta']);a.move(60)
  assert round(float(np.linalg.norm(a.d.xpos[a.b]*1000+offset-a.d.qpos[:3]*1000)),2)==ref['post']['mm']
  for rep in [0,10,5,-5,-10,-15,-20,-25]:
   for i in range(3):
    b=copy.copy(a);b.d=copy.copy(a.d);b.trace=[]
    rec=test(b,i,refs[c,'trim'+str(i)],rep)
    if not rep:
     assert all(rec[k]==old[c,rec['grip']][k] for k in ['gate','peak','lift','carry'])
    print(json.dumps(rec,ensure_ascii=False),file=f,flush=True)
    print(c,i,rep,rec['gate'],rec['peak'],rec['lift'],rec['carry'],flush=True)

