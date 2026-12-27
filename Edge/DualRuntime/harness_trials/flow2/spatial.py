"""Opt-in t0 grip correction on the original path. No simulation state inputs."""
from flow_player import FlowPlayer
from dualloop.rgb_actions import prepare,build
from dualloop.rgb_scheduler import edge

def plan(robot,batch,obs):
 if 't0' not in batch:return prepare(robot,batch,obs)
 paths=prepare(robot,[k for k in batch if k!='t0'],obs)
 o=obs['t0'];y=max(125,o.length/2-50)
 if o.y>=0 or not (330<=o.length<=370):raise ValueError('unexpected t0 geometry')
 paths['t0']=(1,build(robot,o.x,y+abs(o.y)-6,0),build(robot,o.x,y,0),y)
 return paths

class Spatial(FlowPlayer):
 def slide(self,j,x,y,z,dy):
  if j==1 and z==90:
   y-=6
   if dy>0:dy+=6
  return super().slide(j,x,y,z,dy)

def monitor(raw,events):
 def check(label):
  rgb=raw(label)
  if label in ('t0_lift','t0_present'):
   y=edge(rgb[0],0,label[3:],None)
   events.append([label,y])
   if label=='t0_present' and len(events)>1 and events[-2][1]-y>5:
    raise ValueError('t0 visual upward drift before receiver close')
  return rgb
 return check
