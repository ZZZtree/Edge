from base import *
for side in [True,False]:
 c=4 if side else 1
 width[c]=60 if side else 18;length[c]=110 if side else 85
 m=build(c,side=side)
 a=start(m,c,True,0,0,0)
 print('initial',a.d.xpos[a.b],flush=True)
 for x in [130,140,150]:
  for dy in [-10,0,10]:
   target=[-x,-63+dy,56] if side else [-x,-23,85+78+dy]
   r=run(a,side,target,[30,40,40,40,40,45] if side else [30,50,0,0,0,45])
   print(side,x,dy,r['status'],r['peak'],r['touch'],r['xy'],r['z'],flush=True)
