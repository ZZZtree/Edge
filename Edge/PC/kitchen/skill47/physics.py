import sys,json,copy,time
from pathlib import Path
sys.path.insert(0,'rc365')
import open_rig as rig
import numpy as np
out=Path('runs/20261220-skill47')
rig.layout=lambda seed:(['正方形','正方形','三角形','圆形'],rig.shapes)
k=rig.OpenStation(8)
d0=copy.copy(k.d);a0=k.target.copy();state=k.state.copy()
hands=np.r_[9:29,36:56]
limits=k.m.actuator_ctrlrange[hands]
(out/'joints.json').write_text(json.dumps([(k.m.joint(k.idx[h]).name,lim.tolist()) for h,lim in zip(hands,limits)]))
def reset(c):
 k.d=copy.copy(d0);k.target=a0.copy();k.state=state.copy()
 for i,col in enumerate(['红绿黄蓝','绿红蓝黄','蓝黄绿红','黄蓝红绿'][c%4]):
  k.m.geom_rgba[k.m.geom_bodyid==k.m.body('piece'+str(i)).id]=dict(红=[1,0,0,1],绿=[0,1,0,1],黄=[1,1,0,1],蓝=[0,0,1,1])[col]
def radians(code):
 return np.deg2rad([int(a)*10 for a in code])
def trial(c,l,code,ab):
 reset(c)
 result=dict(case=c,level=l,code=code,ok=False)
 target=radians(code)
 angles=np.r_[np.zeros(20) if l==6 else target,target]
 if len(code)!=20 or code[::4]!='00000' or np.any(angles<limits[:,0]) or np.any(angles>limits[:,1]):
  return dict(result,error='invalid')
 if l==6:
  for n in range(200):
   k.target[hands]=angles*min(1,n/100)
   k.step([0,0,.36,0])
  actual=k.d.qpos[k.q[hands]]
  err=float(np.max(abs(actual-np.r_[np.zeros(20),radians(ab)])))
  return dict(result,ok=code==ab and err<.1,exact=code==ab,maxerr_rad=err,tracking_rad=float(np.max(abs(actual-angles))))
 i='ABCD'.index(ab[0]);j='ABCD'.index(ab[1])
 x=k.pos(i)[0]+4;y=k.pos(j)[0]+4
 begin=int(300+190*abs(x))+320
 release=begin+355+315+int(460+210*abs(y-x))+300
 n=0;peak=0;active=0;step=k.step
 def tick(p):
  nonlocal n,peak,active
  n+=1
  v=max(0,min(1,(n-begin)/355,1-(n-release)/260))
  if l>2:k.target[hands]=angles*v*v*(3-2*v)
  step(p)
  if n%10==0:
   peak=max(peak,float(k.pos(i)[2]-.985))
   active=max(active,float(np.max(abs(k.d.qpos[k.q[hands]]))))
 k.step=tick
 t=time.monotonic()
 try:
  k.move(i,ab[1])
  ok,delta=k.stable(i,ab[1])
  result.update(ok=bool(ok),delta_mm=(delta*1000).round(2).tolist(),stable_samples=int(sum(k.samples)),drift_mm=k.drift*1000)
 except (RuntimeError,ValueError) as e:result['error']=str(e)
 finally:del k.step
 return dict(result,peak_m=peak,max_actual_rad=active,contacts=k.fingers,wall_s=time.monotonic()-t,sim_s=n*.005)
def rows(f):return [json.loads(a) for a in (out/f).read_text().splitlines()]

