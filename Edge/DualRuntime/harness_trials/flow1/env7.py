from dualloop.tidy import setup,mj
from dualloop.rgb_actions import Player,prepare,fit,target,mirror
from dualloop.rgb_camera import ColorRig
from dualloop.color_perception import detect
from types import SimpleNamespace
import numpy as np,os,sys,time,json,cv2
from pathlib import Path
cv2.setNumThreads(1)
F=Path(os.environ['F'])
def knots(robot,j,start,x,y,z,dy):
 q=start.copy();out=[start.copy()]
 for d in np.linspace(0,dy,int(abs(dy)/10)+1)[1:]:
  e,p=fit(robot,target(robot,1570,x,y+d,z-210.55,j=j),q,j)
  if e>.45 or np.max(abs(p-q))>.25:raise RuntimeError('slide_ik')
  q=p;out.append(q)
 return np.array(out)
def sample(q,durations):
 s=np.linspace(0,len(q)-1,len(durations)+1)
 chunks=[]
 for i,n in enumerate(durations):
  u=np.linspace(0,1,int(n));v=s[i]+(s[i+1]-s[i])*u*u*(3-2*u)
  k=np.minimum(v.astype(int),len(q)-2)
  chunks.append(q[k]+(q[k+1]-q[k])*(v-k)[:,None])
 return np.vstack(chunks)
def init(i):
 w=setup(i,2,span=10,rgb=True);rig=ColorRig(w)
 im=rig.snap()[0];rig.rr.close()
 o=detect(im)['t0'];src,a,b,y=prepare(w,['t0'],{'t0':o})['t0']
 def send(q):w.cmd[:]=q;w.step()
 p=Player(w,w.home,send,False);p.control=SimpleNamespace(check=lambda:None)
 p.blend({src:a[15],1-src:b[15]},1300)
 p.move({src:(a,150,0)},900);p.fingers([src]);p.move({src:(a,0,90)},700)
 q=knots(w,src,p.q[src,:7],o.x,y+abs(o.y),90,-abs(o.y))
 spec=mj.mjtState.mjSTATE_INTEGRATION
 state=np.empty(mj.mj_stateSize(w.m,spec))
 mj.mj_getState(w.m,w.d,state,spec)
 return dict(state=state,cmd=p.q,q=q,cond=[o.x,abs(o.y)],start=w.pos('t0'))
def sim(w,data,duration):
 w.d=mj.MjData(w.m);mj.mj_setState(w.m,w.d,data['state'],mj.mjtState.mjSTATE_INTEGRATION)
 w.ticks=0;w.collision=None;w.snapshots=[];w.tail=[];w.cmd[:]=data['cmd']
 for q in sample(data['q'],duration):
  w.cmd[1,:7]=q;w.step()
 for _ in range(200):w.step()
 pos=w.pos('t0')
 diff=np.subtract(pos,data['start'])-[0,data['cond'][1],0]
 err=np.linalg.norm(diff)
 return float(err),pos
def demos(i):
 data=init(i);np.savez(F/f's{i}.npz',**data)
 w=setup(i,2,span=10,rgb=True)
 rng=np.random.default_rng(i)
 for scale in (33,48,66):
  n=len(data['q'])-1
  u=np.linspace(-1,1,n)
  d=np.rint(scale*(1+rng.uniform(.05,.35)*u*u+rng.uniform(-.18,.18)*u)).astype(int)
  err,p=sim(w,data,d)
  print(json.dumps([i,data['cond'],d.tolist(),err,p]),flush=True)
if __name__=='__main__':
 for i in range(8300+int(sys.argv[1]),8318,3):demos(i)
