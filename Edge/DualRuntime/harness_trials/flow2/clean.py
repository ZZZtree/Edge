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
for key in sys.argv[2:]:
 seed=int(key);angle=[-18,27,-32,12][seed%4]
 if seed==8201:angle=16
 FlowPlayer.policy='ppo';FlowPlayer.times=[];events=[]
 mode='fast';count=0;hist=[];turn=0
 p=Path(os.environ['G'])/(str(seed)+variant)
 r=tab.run(p,seed,span=10,mode='full')
 (p/'net.json').write_text(json.dumps([angle,FlowPlayer.times,events]))
