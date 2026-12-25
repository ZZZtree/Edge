from station import *
with (out/'cal.jsonl').open('w') as f:
 for c in [1,2,0]:
  m=build(c)
  for key in [original,(30,40,40,40,40,45,'同步'),(30,50,0,0,0,45,'同步')]:
   for x in [-140,-150,-160]:
    for z in ([100,108,116] if c==1 else [98,102,106] if c==2 else [90,100,110]):
     w=[x,-22,z] if c else [x,-z,110]
     r=run(m,c,w,key)
     print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
     if r['ok']:print(r,flush=True)
