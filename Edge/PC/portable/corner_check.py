from PoseDesk import *
from pose_ik import Branches
from sense3 import detect
from scipy.spatial.transform import Rotation
def check(i,center=False):
 layout=[[15,10,30],[-145,-105,24],[145,-100,18],[-145,105,68]]
 if center:
  layout[i][:2],layout[0][:2]=layout[0][:2],layout[i][:2]
 b=Desk(layout,i)
 try:
  o=detect(b.capture(b.d),b.seed,.255,True)
  print(i,center,o,flush=True)
  if not o:return
  ik=Branches(b.robot);a=b.robot; orig=a.solve
  def solve(s,t,q):
   if not trace:trace.append(t)
   return orig(s,t,q)
  a.solve=solve
  import pose_paths
  old=pose_paths.paths
  def path(b,p,mat,seed,ik):
   if not trace:trace.append((p,Rotation.from_matrix(mat).as_quat()[[3,0,1,2]]))
   return old(b,p,mat,seed,ik)
  pose_paths.paths=path
  b.carry_requested=False
  y=o['yaw'];base=np.clip(y,-8,19)
  for j,v in enumerate([[0]*6]+[z[3] for z in suggest(o,read('pool'))]+[[0,0,0,t-base,0,0] for t in [y,y-180]]):
   b.elbow_search=j>=3; trace=[]
   z=attempt(b,o,v,carry=False)
   p,r=trace[0]; rot=Rotation.from_quat(r[[1,2,3,0]]).as_matrix()
   flags=[]
   for joints in [[],[6],[5,6]]:
    ik.lo,ik.hi=a.m.jnt_range[a.ids['r']].T.copy()
    for k in joints:ik.lo[k],ik.hi[k]=(-1.57,1.57) if k==5 else (-3.14159,3.14159)
    flags.append(next(ik.candidates(p,rot,b.start,720),None) is not None)
   print(j,round(b.config[0],2),round(np.linalg.norm(p-ik.s)*1000,1),flags,z['reason'],z['audit_ok'],flush=True)
  pose_paths.paths=old
 finally:b.close()
for center in [False,True]:
 for i in [2,3]:check(i,center)
