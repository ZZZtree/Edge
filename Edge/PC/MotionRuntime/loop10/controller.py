from general import *
import yawstation
def pivot(b,m):
 a=dup(b);a.__class__=yawstation.Station
 d=mj.MjData(m);a.d=d;a.m=m
 for field in ['qpos','qvel','qacc_warmstart','qfrc_applied']:
  u=getattr(d,field);v=getattr(b.d,field)
  u[:3]=v[:3];u[4:]=v[3:]
 d.time=b.d.time;d.ctrl[:]=b.d.ctrl
 mj.mj_forward(m,d)
 assert np.max(np.abs(d.xpos[b.b]-b.d.xpos[b.b]))<.001
 return a
actions={'原位':(0,0,0,0),'左移':(-5,0,0,0),'右移':(5,0,0,0),'前移':(0,8,0,0),'后移':(0,-8,0,0),'升高':(0,0,10,0),'降低':(0,0,-5,0),'左转':(0,0,0,30),'右转':(0,0,0,-30)}
def attempt(b,m,i,action,live=False,record=False):
 dx,dy,dz,yaw=actions[action]
 a=pivot(b,m) if yaw else dup(b)
 if record:a.video=[(0,a.d.qpos.copy(),0)]
 if yaw:a.move(350,turn=np.deg2rad(yaw))
 elif action!='原位':a.move(160,[dx,dy,dz])
 actual=round(float(np.rad2deg(a.d.qpos[3])),2) if yaw else 0
 before=len(a.trace)
 if a.stop:
  r=dict(status=a.stop,stop=a.stop,z=a.trace[-1][0],pair=False)
 else:
  r=rollout(a,i,0,live)
 r.update(angle=actual,offset_ms=before*5)
 if not live:
  r['reason']=r['stop'] or ('抬升脱离' if not r['pair'] else ('高度不足或超限' if not 40<=r['z']<=60 else '可执行'))
 if record:return r,a.video,a.m
 return r
def states():
 for c in [8,2,6,4,5,9,0,1,3,7,10,11,12,13,14,15]:
  m=build(c);ym=yawstation.build(c)
  for b,k in setups(c,m):
   if k['g']>=2:break
   if k['i']==2 and k['dz']==0:
    yield b,ym,k
if __name__=='__main__':
 for b,ym,k in states():
  for act in ['左转','右转']:
   print(k['item'],act,attempt(b,ym,2,act),flush=True)
  if k['c']==6:break
