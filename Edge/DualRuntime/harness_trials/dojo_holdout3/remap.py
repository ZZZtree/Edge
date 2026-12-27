from pathlib import Path
import json
p=Path(__file__).resolve().parent
xs=[]
for x in json.loads((p/'cases.json').read_text()):
 if x['i'] not in (0,4,11,16,20,22,25,28):continue
 names=''.join(c for c in '甲乙丙丁戊己' if c in x['scene'])
 x['scene']=x['scene'].translate(str.maketrans(names,names[::-1]))
 xs.append(x)
(p/'swapped.json').write_text(json.dumps(xs,ensure_ascii=False))
(p/'swap_test.py').write_text((p/'test.py').read_text().replace('cases.json','swapped.json').replace("mode=='guided'","mode=='swap'"))
