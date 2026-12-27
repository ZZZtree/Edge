from .tidy import setup,DATA,np,mj
from .rgb_camera import ColorRig
from .rgb_repair import confirm
from .color_perception import Detection
import json
for p in sorted((DATA/'rgb_rate1').glob('*/result.json')):
 r=json.loads(p.read_text())
 if r.get('error')!='reobserve t1':continue
 w=setup(r['seed'],2,span=r['span'],rgb=True)
 rig=ColorRig(w)
 a=rig.snap()[0]
 w.d.qpos[:]=np.load(p.parent/'replay.npz')['q'][-1];mj.mj_forward(w.m,w.d)
 b=rig.snap()[0];rig.rr.close()
 print(r['seed'],r['span'],confirm(b,a,Detection(**r['obs']['t1'])))
