from trials import *
with (out/'sweep.jsonl').open('w') as f:
 for c in [1,2,0]:
  m=build(c)
  choices=[(1,cases()[1]),(5,cases()[5]),(6,(30,60,60,60,60,45,'同步')),(7,(30,60,0,0,0,45,'同步'))]
  for i,key in choices:
   for x in [-135,-150,-165]:
    for height in ([105,115,125] if c==1 else [100,105,110] if c==2 else [100,110,120]):
     xyz=[x,-height,110] if not c else [x,-22,height]
     a=trial(m,c,key,xyz);a['pose']=i
     print(json.dumps(a,ensure_ascii=False),file=f,flush=True)
     if a['ok']:print('PASS',c,i,xyz,a['min_mm'],flush=True)
   print(c,i,flush=True)
