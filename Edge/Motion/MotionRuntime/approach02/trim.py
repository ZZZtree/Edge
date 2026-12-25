from grab import *
def rows(mode):return list(map(json.loads,(root/(mode+'.jsonl')).read_text().splitlines()))
with (root/'trim.jsonl').open('w') as f:
 for row in rows('axis'):
  if not row['success']:continue
  c=row['c'];m=build(c);cam=Camera(m)
  try:
   a=spawn(m,c,starts[c])
   for r in row['path']:
    if 'move' in r:a.move(210,r['move']);a.move(60)
   view=read(a,cam,None)
   assert view['mm']==row['path'][-1]['mm']
   # Additional low-level alignment based only on images.
   corr=np.round(view['est']).tolist()
   a.move(220,corr);a.move(60)
   post=read(a,cam,'trim'+str(c))
   import copy
   saved=copy.copy(a.d)
   for i,grip in enumerate(['拇食二指','拇食中三指','五指']):
    b=copy.copy(a);b.d=copy.copy(saved);b.trace=list(a.trace)
    rec=dict(c=c,mode='trim'+str(i),post=post,delta=corr,chosen=grip==row['grasp']['grip'])
    grab(b,cam,rec,lambda *args:grip)
    print(json.dumps(rec,ensure_ascii=False),file=f,flush=True)
    print(c,post['mm'],grip,rec['grasp']['ok'],rec['grasp']['pen'],flush=True)
  finally:cam.close()
