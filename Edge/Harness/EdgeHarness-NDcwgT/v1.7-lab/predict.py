"""Finite-horizon shooting with replanning from measured MuJoCo state."""
import time
import numpy as np
import mujoco as mj
from mujoco import rollout
from world import ik

FULL=mj.mjtState.mjSTATE_FULLPHYSICS
SPEC=mj.mjtState.mjSTATE_CTRL|mj.mjtState.mjSTATE_QFRC_APPLIED

def xyz(model,states,key):
 a=1+model.jnt_qposadr[model.body(key).jntadr[0]]
 return states[:,:,a:a+3]

def choose(s,points,k,upper):
 start=time.perf_counter()
 m=s.m;n=len(points);batch=s.budget
 workers=min(batch, getattr(s,'rollout_workers',4))
 if len(getattr(s,'pool',[]))!=workers:s.pool=[mj.MjData(m) for _ in range(workers)]
 init=np.empty(mj.mj_stateSize(m,FULL))
 mj.mj_getState(m,s.d,init,FULL)
 # Sample progress rates and finger closure jointly, preserving a nominal option.
 rates=np.array([1.,.85,1.10,1.,.94,1.05,1.08,.92,.96,1.02,1.11,.82])[:batch]
 bias=np.array([0.,.018,-.20,-.015,.035,-.045,.008,-.105,.012,-.012,-.14,.05])[:batch]
 idx=np.clip(np.rint(np.arange(1,n+1)[None,:]*rates[:,None]).astype(int)-1,0,n-1)
 q=np.array([ik(v) for v in points])
 q[:,4]+=s.yaw
 grips=np.clip(s.grip+bias[:,None]*np.minimum(1.,np.arange(1,n+1)/30),0,1.2)
 u=np.zeros((batch,n,m.nu+m.nv))
 u[:,:,:6]=q[idx]
 u[:,:,6:21]=np.tile(np.stack([-.16+.21*grips,.30*grips,.33*grips],axis=-1),(1,1,5))
 u[:,:,21:]=s.d.qfrc_applied
 st,_=rollout.rollout(m,s.pool,np.repeat(init[None],batch,axis=0),u,control_spec=SPEC,persistent_pool=True)
 obj=xyz(m,st,k)
 expected=points[idx]+(s.xyz(k)-s.xyz('palm'))
 err=np.linalg.norm(obj-expected,axis=-1)
 drift=np.zeros(batch)
 if upper:
  other=xyz(m,st,upper)
  drift=np.max(np.linalg.norm((other-obj)-(s.xyz(upper)-s.xyz(k)),axis=2),axis=1)
 valid=(err.max(axis=1)<.026)&(drift<.008)&np.isfinite(st).all(axis=(1,2))
 residual=np.linalg.norm(obj[:,-1]-expected[0,-1],axis=-1)
 cost=err.mean(1)+residual*.55+drift*2+.003*np.abs(bias)+.0008*np.abs(rates-1.)
 best=int(np.argmin(np.where(valid,cost,np.inf)))
 s.pred.append(dict(phase=s.phase,ms=round((time.perf_counter()-start)*1000,3),batch=batch,horizon_ms=n*2,
                    feasible=int(sum(valid)),winner=best if valid.any() else -1,rate=float(rates[best]),bias=float(bias[best]),
                    drift_mm=round(float(drift[best]*1000),3),tracking_mm=round(float(err[best].mean()*1000),3)))
 if not valid.any():raise ValueError('候选轨迹均未通过持物与稳定性检查')
 return u[best],idx[best],grips[best]

def carry(s,end,key,upper=None,seconds=1.):
 """Re-evaluate every 120 simulated ms. Execute only the selected prefix."""
 a=s.target.copy();delta=np.asarray(end)-a
 total=int(seconds*500);i=0
 while i<total:
  t=np.minimum(1.,(i+np.arange(1,121))/total)
  points=a[None,:]+(t*t*(3-2*t))[:,None]*delta
  u,ix,g=choose(s,points,key,upper)
  for j in range(60):
   s.target=points[ix[j]]
   s.d.ctrl[:]=u[j,:21];s.grip=g[j]
   # Use the chosen grip command for this tick, then re-measure contact.
   s.predicting=True
   try:s.step()
   finally:s.predicting=False
   yield
   if i+ix[j]+1>=total:break
  i+=ix[j]+1
 yield from s.wait(.12)
 if not s.contact(key):raise ValueError('末端抓取丢失')
