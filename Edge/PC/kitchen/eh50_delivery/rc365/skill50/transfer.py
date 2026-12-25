from servo50 import runset
for mode in ('fixed','servo'):
 # Fixed uses the original profile with no correction.
 if mode=='fixed':
  from experiment50 import bench,Tri,Station,build,out,json
  m=build(2);cam=Tri(m,2)
  try:
   with (out/'testfixed.jsonl').open('w') as f:
    for dx in [-17,-7,6,15]:
     a=bench(2,m,cam,dx,'fixed',None)
     print(json.dumps(a,ensure_ascii=False),file=f,flush=True)
  finally:cam.close()
 else:runset('testservo',lambda k,o,r:r,[2],[-17,-7,6,15])

