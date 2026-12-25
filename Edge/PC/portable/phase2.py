from motion.marvin import *
from pathlib import Path
import json
a=Marvin();m=a.m;home=a.home
out=Path(__file__).parent/'results'
def trial(s,x):
 q=home.copy();q[m.jnt_qposadr[a.ids[s][1]]]=-x
 return q
def loop(s,x):
 path=np.linspace(home,trial(s,x),521)
 return np.vstack((path,path[::-1]))
def play(path,side=None):
 d=mj.MjData(m);mj.mj_forward(m,d)
 ix=m.actuator_trnid[:,0]
 err=[];hits=[]
 for i,q in enumerate(path):
  d.ctrl[:]=q[m.jnt_qposadr[ix]]+d.qfrc_bias[m.jnt_dofadr[ix]]/m.actuator_gainprm[:,0]
  d.ctrl[:]+=1.5*(q[m.jnt_qposadr[ix]]-d.qpos[m.jnt_qposadr[ix]])
  mj.mj_step(m,d)
  if a.contacts(d) and not hits:hits=[i,a.contacts(d)]
  err.append(np.max(abs(d.qpos[m.jnt_qposadr[a.arm]]-q[m.jnt_qposadr[a.arm]])))
 assert np.isfinite(d.qpos).all()
 delta=[]
 if side:
  mj.mj_forward(m,d)
  a.fk(path[-1]);p,r=a.pose(side)
  b=d.body(side+'_arm_link7')
  vec=np.empty(3);mj.mju_subQuat(vec,b.xquat,r)
  delta=[float(1000*np.linalg.norm(b.xpos-p)),float(np.rad2deg(np.linalg.norm(vec)))]
 assert not hits,hits
 return dict(end_mm_deg=delta,seconds=d.time,hit=hits,peak_rad=float(max(err)),final_rad=float(err[-1]))
report={}
for x in [1.2,1.90]:
 l,r=loop('l',x),loop('r',x)
 conflict=a.check(l+r-home)
 mode,p=a.coordinate(l,r)
 print(mode,conflict,flush=True)
 assert mode==('parallel' if x<1.5 else 'serial')
 # Smooth each excursion and slow to 2.08 seconds one way
 u=np.linspace(0,1,2081);u=(1-np.cos(np.pi*u))/2
 def smooth(q):
  w=home+u[:,None]*(q-home)
  return np.vstack([w,w[::-1]])
 l,r=smooth(trial('l',x)),smooth(trial('r',x))
 path=l+r-home if mode=='parallel' else np.vstack([l,r])
 assert not a.check(path)
 report[mode]=dict(blocked=conflict,tracking=play(path))
 print(report[mode])
rng=np.random.default_rng(2601)
for s in 'lr':
 ix=m.jnt_qposadr[a.ids[s]]
 q=home.copy();q[ix]=[-.35,-.8,-.1,-.8,0,0,0] if s=='l' else [.35,-.8,.1,-.8,0,0,0]
 a.fk(q);pos,rot=a.pose(s)
 seq=[q];errors=[]
 for ang in np.linspace(0,np.pi/2,91):
  target=np.empty(4);mj.mju_mulQuat(target,rot,np.array([np.cos(ang/2),np.sin(ang/2),0.,0.]))
  z=a.solve(s,(pos,target),seq[-1]);assert z is not None,(s,ang)
  p,b=a.pose(s);diff=np.empty(3);mj.mju_subQuat(diff,b,target)
  errors.append([np.linalg.norm(pos-p)*1000,np.rad2deg(np.linalg.norm(diff))])
  seq.append(z)
 path=np.vstack([a.path(i,j) for i,j in zip(seq,seq[1:])])
 assert not a.check(path)
 pts=[];hits=0
 for _ in range(80):
  goal=q.copy();goal[ix]+=rng.uniform(-.23,.23,7)
  a.fk(goal);t=a.pose(s)
  sol=a.solve(s,t,q)
  if sol is not None and not a.check(a.path(q,sol)):hits+=1
 assert a.solve(s,(np.array([2.,0,0]),rot),q) is None
 for _ in range(1500):
  z=home.copy();z[ix]=rng.uniform(*m.jnt_range[a.ids[s]].T)
  a.fk(z)
  if not a.contacts(a.d):pts.append(np.r_[*a.pose(s)])
 np.savetxt(out/f'workspace_{s}.csv',pts,delimiter=',',header='x,y,z,qw,qx,qy,qz')
 np.savetxt(out/f'roll_{s}.csv',np.array(seq)[1:,ix],delimiter=',')
 track=play(np.vstack([np.linspace(home,q,2400),path.repeat(8,axis=0),np.tile(seq[-1],(500,1))]),s)
 report[s]=dict(roll_tracking=track,ik=hits,total=80,workspace=len(pts),roll_max_mm_deg=np.max(errors,axis=0).tolist(),max_step_deg=float(np.rad2deg(np.max(abs(np.diff(seq,axis=0))))))
 print(s,report[s])
(out/'phase2.json').write_text(json.dumps(report,indent=2))

