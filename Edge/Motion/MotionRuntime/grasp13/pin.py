from base import *
c=1;width[c]=18;length[c]=85
for side in (False,True):
 m=build(c,side=side);a=start(m,c,True,0,0,0)
 for z in ([158,146] if not side else [54]):
  for x in [139,144,149]:
   for ang in [35,40,45]:
    r=run(a,False,[-x,-72 if side else -26,z],[24,ang,0,0,0,45])
    print(side,x,z,ang,r['status'],r['peak'],r['touch'],r['xy'],flush=True)
