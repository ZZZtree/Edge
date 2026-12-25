from scene06 import *
import copy
def rows(key):return list(map(json.loads,(root/(key+'.jsonl')).read_text().splitlines()))
def opp(h):return 'tf' in h and bool(set(h)&{'if','mf','rf','lf'})
def held(a):
 hist=a.trace[-41:]
 return bool(min(z for z,h in hist)>=90 and max(z for z,h in hist)<=110 and sum(opp(h) for z,h in hist)>=39)
def run(a,cam,idx,ref,live):
 c=a.c;a.failed='';a.cross=0;a.guard=True;a.peak=[0.,0.,0.];a.warned=False
 data=dict(idx=idx,item=items[c],dz=ref['dz'],grip=ref['grip'],live=live,seq=[],lift=False,carry=False)
 start=a.d.time;origin=a.d.xpos[a.b].copy()
 def observe(tag):
  try:return cam.read(a,f'{idx}_{tag}')[0]
  except RuntimeError:return None
 pass
 changes=[]
 def check(n):
  if a.pressure<2.4 or not a.trace[-1][1] or opp(a.trace[-1][1]) or changes:return []
  changes.append(n)
  return [0,0,5]
 a.check=check
 a.move(400,[0,0,102+max(0,width[c]-31.3)*.8-155-width[c]/2+ref['dz']])
 if not a.failed:
  a.monitor=live
  a.move(500,cmd=vec([30,40,40,40,40,45] if ref['grip']=='五指' else [30,50,50,0,0,45]))
  a.monitor=False
 if not a.failed:a.move(100)
 if not a.failed and opp(a.trace[-1][1]):
  a.move(500,[0,0,100])
  if not a.failed:a.move(205)
  data['lift']=not a.failed and held(a)
  if data['lift']:
   xy=a.d.xpos[a.b,:2].copy()
   a.move(600,[100,0,0])
   if not a.failed:a.move(205)
   data['carry']=bool(not a.failed and held(a) and min(z for z,h in a.trace[-161:])>=90 and np.linalg.norm((a.d.xpos[a.b,:2]-xy)*1000-[100,0])<=15)
  status='通过' if data['carry'] else ('搬运失败' if data['lift'] else '抬升失败')
 else:status='缺对向接触'
 data.update(status=a.failed or status,ms=round((a.d.time-start)*1000),peak=a.peak,changes=changes,xyz=((a.d.xpos[a.b]-origin)*1000).round(2).tolist())
 return data
try:
 with (root/'fast.jsonl').open('w') as dest:
  idx=0
  for row in rows('axis'):
   c=row['c'];m=build(c);cam=None
   try:
    a=spawn(m,c,starts[c])
    for p in row['path']:
     if 'move' in p:a.move(210,p['move']);a.move(60)
    corr=next(q['delta'] for q in rows('trim') if q['c']==c)
    a.move(220,corr);a.move(60)
    for ref in rows('scan'):
     if ref['c']!=c or not ((ref['grip']=='五指' and ref['dz']==0) or (ref['carry']) or (c==4 and ref['grip']=='五指' and ref['dz']==-15)):continue
     for live in (True,):
      b=copy.copy(a);b.d=copy.copy(a.d);b.trace=[]
      rec=run(b,cam,idx,ref,live)
      print(json.dumps(rec,ensure_ascii=False),file=dest,flush=True)
      print('CASE',idx,c,live,rec['status'],rec['changes'],rec['ms'],flush=True)
     idx+=1
   finally:pass
finally:pass

