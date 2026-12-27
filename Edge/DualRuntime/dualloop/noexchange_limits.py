"""Identify joint and trajectory sample in failed first-candidate replay."""
from .shape_scene import create
from .shape_test import motion
from .dual_offset import DATA,np
import json,sys
base=DATA/sys.argv[1]
out=[]
for r in map(json.loads,(base/'rows.jsonl').open()):
    if r['exp']!='双' or r['error']!='limit':continue
    obs=json.loads((base/r['run']/'result.json').read_text())['objects']
    w,_=create(r['seed'],0)
    try:motion(w,obs)
    except RuntimeError as e:
        if str(e)!='limit':continue
        t=e.__traceback__
        while t.tb_next:t=t.tb_next
        f=t.tb_frame.f_locals
        j=f['j'];path=f['path'][j,:,:7];lim=f['r']
        err=np.maximum(path-lim[:,1],lim[:,0]-path)
        ti,k=np.unravel_index(err.argmax(),err.shape)
        data=dict(seed=r['seed'],dx=r['dx'],hand='左右'[j],joint=int(k+1),tick=int(ti),over_deg=round(float(np.rad2deg(err[ti,k])),2))
        out.append(data);print(data)
(base/'limits.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
