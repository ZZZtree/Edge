from fast import infer,prefix,note
from pathlib import Path
import json
p=Path('mini/general')
out=p/'replay'
out.mkdir()
# Select frames by scenario, not by the answers of the optimized planner.
frames=['case0/j0','case1/j3','case1/j4','case3/j0']
control=prefix+note[note.index(' Holding'):]
for i,src in enumerate(frames):
    f=p/(src+'.json')
    for k in range(4):
        code=(i+k)%4
        small=bool(code&1)
        short=bool(code&2)
        res=infer(f,prefix if short else control,small=small,compact=short)
        res.update(source=src)
        (out/f'{i}-{code}.json').write_text(json.dumps(res,indent=1))
        print(src,code,res['seconds'],res['answer'],flush=True)
