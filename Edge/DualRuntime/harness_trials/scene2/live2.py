from event import Event
from dualloop import rgb_table
from dualloop.brain import Brain
from dualloop.tidy_gui import PROMPT
from detector import World,root
from event import Event
import cv2,numpy as np,json,time,os
cv2.setNumThreads(1)
net=World()
for _ in range(5):net(np.load(root/'d_9102_normal_00.npz')['rgb'][:1])
brain=Brain()
orig=rgb_table.ColorRig
def request(graph,prompt):
 compact=[[n['id'],n['center_px'],n['base_m']] for n in graph['nodes']]
 return dict(system='你是双臂任务规划器。根据用户指令，依次给出蓝色、绿色、橙色物品各自的收纳目标。左侧用左，右侧用右，交换到对面用换。输出三个字。',text='场景图[编号,图像中心,基座坐标或未知]='+json.dumps(compact,separators=(',',':'))+'。指令：'+prompt,grammar='root ::= [左右换] [左右换] [左右换]')
try:
 for seed in [9127,9128,9129]:
  p=Event(net);rules={};records=[]
  class Rig(orig):
   def snap(self):
    views=super().snap()
    cams=[]
    for name in ('view2','wrist_cam_left','wrist_cam_right'):
     c=self.w.d.camera(name);cams.append([*c.xpos,*c.xmat,self.w.m.camera(name).fovy[0]])
    # Sparse checkpoints: never trust an estimate as a new grasp observation.
    g=p.step(views,np.array(cams),len(records),critical=True)
    if not records:
     ans=brain(request(g,PROMPT)).strip()
     print('plan',seed,ans,flush=True)
     if len(ans)!=3:raise ValueError('invalid response')
     rules.update(zip(['blue','green','orange'],[dict(左='left',右='right',换='swap')[a] for a in ans]))
    records.append(g)
    return views
  rgb_table.ColorRig=Rig
  path=root/f'run{seed}_1'
  r=rgb_table.run(path,seed,8,'full',fault='normal',dynamic=True,stations=(360,450,540,630),two_chains=True,rules=rules)
  (path/'graphs.json').write_text(json.dumps(records))
  print('RESULT',seed,r['wall'],r.get('error'),len(records),flush=True)
finally:brain.close()
