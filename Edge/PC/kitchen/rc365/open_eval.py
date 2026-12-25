from open_rig import layout
from open_plan import plan
for seed in (10,11,29):
 a,b=layout(seed)
 obj=lambda x:'ABCD'[a.index(x)]
 for text,ref in [('把圆形块放在三角形上面',obj('圆形')+obj('三角形')),('正方形垫底，上面放长方形',obj('长方形')+obj('正方形')),('只将三角形放入对应的槽',obj('三角形')+str(b.index('三角形')+1)),('先把圆形放在正方形上，再把三角形放到长方形上',obj('圆形')+obj('正方形')+','+obj('三角形')+obj('长方形'))]:
  raw,ms=plan(text,a,b)
  print(seed,text,ref,raw,ms,raw==ref)
