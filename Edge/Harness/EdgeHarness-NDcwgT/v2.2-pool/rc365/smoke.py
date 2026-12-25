import sys,time
from PIL import Image
import numpy as np
from robocasa.utils.env_utils import create_env
from robocasa.models.objects.kitchen_object_utils import OBJ_CATEGORIES,OBJ_GROUPS
for group,cats in list(OBJ_GROUPS.items()):
 OBJ_GROUPS[group]=[c for c in cats if "lightwheel" in OBJ_CATEGORIES[c] and OBJ_CATEGORIES[c]["lightwheel"].mjcf_paths]
task=sys.argv[1]
seed=int(sys.argv[2])
t=time.monotonic()
e=create_env(task,seed=seed,layout_and_style_ids=[(1,1)],obj_registries=('lightwheel',),camera_names=['robot0_agentview_left','robot0_agentview_right'],camera_widths=640,camera_heights=432)
try:
 o=e.reset()
 print('READY',time.monotonic()-t,e.get_ep_meta()['lang'],e.action_dim,e.drawer.get_door_state(env=e),e._check_success(),list(e.objects))
 for k in o:
  if k.endswith('_image'):Image.fromarray(o[k][::-1]).save(task+str(seed)+k+'.jpg',quality=94)
 import json;open(task+str(seed)+".meta","w").write(json.dumps(dict(lang=e.get_ep_meta()["lang"],opening=float(next(iter(e.drawer.get_door_state(env=e).values()))))))
 a=np.zeros(e.action_dim)
 a[0]=.25
 a[-1]=-1
 q=e.sim.data.qpos.copy()
 t=time.monotonic()
 for _ in range(5):o,reward,done,info=e.step(a)
 print('STEPS',time.monotonic()-t,np.linalg.norm(e.sim.data.qpos-q),e.drawer.get_door_state(env=e),e._check_success())
finally:e.close()
