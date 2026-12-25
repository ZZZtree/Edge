from agent import execute
from pathlib import Path
from itertools import permutations
import random,json,sys,traceback,time
rng=random.Random(4261)
layouts=rng.sample(list(permutations([0,1,2,None])),8)
colors=['\u7ea2','\u84dd','\u7eff']
cases=[]
for i,layout in enumerate(layouts):
 a,b=rng.sample(range(3),2)
 x,y=colors[a],colors[b]
 if i%2:
    text=f'\u8bf7\u628a{x}\u8272\u79ef\u6728\u79fb\u5230\u7a7a\u4f4d\uff0c\u5176\u4ed6\u79ef\u6728\u7559\u5728\u539f\u4f4d\u3002'
    b=None
 else:
    text=f'\u628a{x}\u8272\u65b9\u5757\u653e\u5230{y}\u8272\u65b9\u5757\u4e0a\u9762\u3002'
 cases.append(dict(id='case'+str(i),layout=layout,text=text,item=a,base=b,drop=i in (6,7)))
p=Path('mini/general')
(p/'cases.json').write_text(json.dumps(cases,indent=1,ensure_ascii=False))
for c in cases:
 if (p/c['id']).exists():continue
 try:execute(c['id'],c['layout'],c['text'],True,c['drop'])
 except Exception:traceback.print_exc()
