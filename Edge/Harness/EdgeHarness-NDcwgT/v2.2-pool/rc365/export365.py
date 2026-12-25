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
 import json,xml.etree.ElementTree as ET
 root=ET.fromstring(e.model.get_xml())
 print([(n.tag,len(n)) for n in root])
 print([(n.tag,n.get('name')) for n in root.find('worldbody')][-25:])
 print(e.drawer.name,e.drawer.get_door_state(env=e))
 open('scene.xml','w').write(e.model.get_xml())
 m=e.sim.model
 q={m.joint_id2name(i):np.asarray(e.sim.data.get_joint_qpos(m.joint_id2name(i))).tolist() for i in range(m.njnt)}
 json.dump(q,open('pose.json','w'))
finally:e.close()
