from storage import *
i=int(sys.argv[1]);b=World(*layout(),i);o=detect(b.capture(b.d),b.seed,.255,True)
try:
 for v in ([[-30,-30,0,o['yaw']-10,0,0]] if i==103 else [[0,0,0,0,-3,-2],[0,0,0,0,0,-2]]):
  b.elbow_search=i==103;orig=b.d
  r=attempt(b,o,v,True,carry=False)
  if r['audit_ok']:
   for n in [16,20,22,24,26,30,14]:
    b.travel=n
    s,d=transfer(b,'盘' if i==103 else '盒',0,release=20 if i==103 else 32)
    print(i,v[4],n,s, np.round((d.xpos[b.obj]-T)*1000,2),d.qvel[-6:].round(3),flush=True)
  b.d=orig
finally:b.close()
