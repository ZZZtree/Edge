from policy6 import *
from dualloop import rgb_table as tab,rgb_scheduler as sched
from dualloop.color_perception import Detection
from pathlib import Path
orig=sched.prepare
def setup6(*args,**kw):
 w=setup(*args,**kw)
 idx=w.m.jnt_qposadr[w.m.body_jntadr[w.m.body('p00').id]]
 w.d.qpos[idx+3:idx+7]=[np.cos(np.radians(angle/2)),0,0,np.sin(np.radians(angle/2))]
 mj.mj_forward(w.m,w.d)
 return w
def vision(im,partial=False,columns=2):
 global count,turn
 if mode=='base' or count>=2:return detect(im,partial,columns)
 count+=1
 obs=detect(im,True)
 x,y,a=predict(im,mode);hist.append([x,y,a])
 if not partial:turn=a
 obs['blue']=[d for d in obs['blue'] if d.x>505]+[Detection('blue',x,y,100.,49.,340.)]
 if partial:return obs
 out={}
 for k,ls in obs.items():
  if len(ls)!=2:raise ValueError(k+'_count_'+str(len(ls)))
  for i,d in enumerate(sorted(ls,key=lambda d:d.x)):out['t'+str(i) if k=='orange' else 'p'+str(i)+str(int(k=='green'))]=d
 return out
def prep(robot,batch,obs):
 if 'p00' not in batch or mode=='base':return orig(robot,batch,obs)
 d=obs['p00'];ans=orig(robot,[k for k in batch if k!='p00'],obs)
 ans['p00']=(0,path(robot,d.x,d.y,turn),build(robot,435,545,0),0)
 return ans
tab.setup=setup6;tab.detect=sched.detect=vision;sched.prepare=prep
from flow_player import FlowPlayer
tab.Player=FlowPlayer
from spatial import Spatial,plan,monitor
variant=sys.argv[1]
if variant=='new':
 tab.Player=Spatial;orig=plan
 oldschedule=sched.schedule
 def guarded(player,obs,snap,*a,**kw):return oldschedule(player,obs,monitor(snap,events),*a,**kw)
 sched.schedule=guarded
import copy
import cv2
from dualloop.color_perception import mask
from dualloop.rgb_scheduler import edge
from dualloop.rgb_actions import prepare
from flow_player import FlowPlayer
import time
def bind(*a,**kw):
 global world
 world=setup6(*a,**kw)
 return world
tab.setup=bind
class StopPreview(Exception):pass
class Adaptive(Spatial):
 def slide(self,*args):
  if self.adjust:return super().slide(*args)
  return FlowPlayer.slide(self,*args)
 def transfer(self,k,o,paths,watch):
  self.adjust=False
  if k=='t0':
   t=time.perf_counter()
   sim=copy.copy(world);sim.d=copy.copy(world.d)
   sim.cmd=world.cmd.copy();sim.goal=world.goal.copy()
   sim.tail=[];sim.snapshots=[];sim.monitor=None
   def send(q):sim.cmd[:]=q;sim.step()
   shadow=FlowPlayer(self.robot,self.q,send,False)
   shadow.control=self.control
   rows={}
   with mj.Renderer(sim.m,height=600,width=960) as rr:
    def look(label):
     if label in ('lift','present'):
      rr.update_scene(sim.d,camera='view2')
      im=rr.render();rows[label]=edge(im,o.row,label,None)
      comps=cv2.connectedComponentsWithStats(mask(im,'orange'))[2][1:]
      rows[label+'_height']=max([int(h) for u,v,b,h,n in comps if n>2000 and u<480 and u+b>480]+[0])
     if label=='present':raise StopPreview
    try:shadow.transfer(k,o,paths,look)
    except StopPreview:pass
   self.adjust=rows['lift']-rows['present']>5 or rows['present_height']>121
   if self.adjust:paths=plan(self.robot,[k],{k:o})[k]
   events.append(dict(rows=rows,adjust=self.adjust,ms=1000*(time.perf_counter()-t)))
  return super().transfer(k,o,paths,watch)
tab.Player=Adaptive
for key in sys.argv[2:]:
 seed=int(key);angle={8200:0,8201:16,8202:-34,8203:37}.get(seed,[-18,27,-32,12][seed%4])
 FlowPlayer.policy='ppo';FlowPlayer.times=[];events=[]
 mode='fast';count=0;hist=[];turn=0
 p=Path(os.environ['G'])/(str(seed)+variant)
 r=tab.run(p,seed,span=10,mode='full')
 (p/'net.json').write_text(json.dumps([angle,FlowPlayer.times,events]))
