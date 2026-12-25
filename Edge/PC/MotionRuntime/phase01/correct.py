from pathlib import Path
import sys,json
sys.path.insert(0,'rc365')
from rig import Kitchen,joint,drawer,np
out=Path(__file__).parent/'results'
k=Kitchen('drawer')
print('axis',k.m.joint(joint).axis,k.m.joint(joint).range)
q=np.zeros(4);t=0
def move(label,n,target):
 global q,t
 readings=[]
 for i in range(1,n+1):
  a=i/n;v=a*a*(3-2*a)
  j,u,s,z=q*(1-v)+np.array(target)*v
  lo=min(int(j),41)
  k.target[k.arms]=k.path[lo]+(j-lo)*(k.path[lo+1]-k.path[lo])
  k.step([u,s,z,0]);t+=5
  h={b[0] for p in k.touch() if drawer in p for b in p if b.startswith(('l_','r_'))}
  readings.append([t,round(k.opening()*330,3),round(float(-k.d.joint('rail').qpos[0])*1000,3),len(h)])
 q=np.array(target)
 print(label,readings[-1],sum(x[-1]==2 for x in readings),flush=True)
 print(json.dumps(dict(stage=label,target=target,samples=readings)),file=f,flush=True)
with (out/'correct.jsonl').open('w') as f:
 move('approach',270,[20,0,0,0]);move('contact',85,[20,0,0,0])
 for label,value in [('pull150',150),('pull300',300),('push150',150),('push0',0)]:
  move(label,300,[20,-value/1000,0,0]);move(label+'_hold',90,[20,-value/1000,0,0])
  error=value-k.opening()*330
  if abs(error)>1:
   rail=q[1]-float(np.clip(error,-12,12))*.001
   move(label+'_correct',90,[20,rail,0,0]);move(label+'_verify',60,[20,rail,0,0])
 move('open_hands',210,[0,.010,0,0]);move('settle',100,[0,0,0,0])

