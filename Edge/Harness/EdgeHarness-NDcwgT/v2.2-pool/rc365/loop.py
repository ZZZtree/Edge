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
 s=e.sim;m=s.model;d=s.data
 arm=e.robots[0].part_controllers['right']
 print(e.drawer.name,e.drawer.pos,e.drawer.width,e.drawer.depth,e.drawer.height,arm.origin_ori,arm.origin_pos)
 print([(k,v) for k,v in o.items() if 'eef_pos' in k])
 import cv2
 from policy import ask
 video=cv2.VideoWriter('close.avi',cv2.VideoWriter_fourcc(*'MJPG'),20,(640,432))
 def capture():
  video.write(o['robot0_agentview_right_image'][::-1,:,::-1].copy())
 def decide(n):
  from pathlib import Path
  import json
  imgs=[]
  for side in ['left','right']:
   im=Path(f'phase{n}-{side}.jpg')
   Image.fromarray(o['robot0_agentview_'+side+'_image'][::-1]).save(im,quality=94)
   imgs.append(im)
  x=float(next(iter(e.drawer.get_door_state(env=e).values())))
  row=ask(imgs,'推回右侧最上层抽屉',f'目标抽屉行程传感器读数为{x*100:.2f}%，0%全关，100%全开。')
  print('DECISION',x,row)
  Path(f'phase{n}.json').write_text(json.dumps(row,ensure_ascii=False))
  return row['raw'].split('|')[-1]
 assert e.get_ep_meta()['lang']=='Close the right drawer.'
 if decide(0)=='推回':
  a=np.zeros(e.action_dim);a[-1]=-1;a[6]=1
  for idx,target in enumerate([[3.73,-.99,1.18],[3.73,-1.015,.79],[3.73,-.56,.79]]):
   for k in range(65):
    pos=o['robot0_eef_pos']
    a[:3]=np.clip(arm.origin_ori.T@(target-pos)*13,-.65,.65)
    o,_,_,_=e.step(a);capture()
    if k%15==0:print(idx,k,pos,e.drawer.get_door_state(env=e))
    if e._check_success() or np.linalg.norm(target-pos)<.015:break
   Image.fromarray(o['robot0_agentview_right_image'][::-1]).save(f'push{idx}.jpg')
  print('RESULT',e.drawer.get_door_state(env=e),e._check_success())
  a[:3]=0
  for k in range(12):o,_,_,_=e.step(a);capture()
  print('END',e._check_success(),e.drawer.get_door_state(env=e))
  print('NEXT',decide(1))
 video.release()
finally:e.close()
