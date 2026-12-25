from PoseDesk import Desk
from pose_ik import Branches,R,np
from angle_run import attempt,configure,pitch,T
from sense3 import detect
import sys,json
class Setup:
 def __init__(self,*args):pass
 def test(self,*args):return {}
def setup(i=3):
 b=Desk([[15,10,30],[-145,-105,24],[145,-100,18],[-145,105,int(sys.argv[2])]],i)
 b.elbow_search=True;b.carry_requested=False
 o=detect(b.capture(b.d),b.seed,.255,True)
 return b,o
def grid(b,o):
 ik=Branches(b.robot)
 k=configure(b,o,2)
 base,p0=b.config[:2]
 for err in [0,-10,10,-20,20,-30,30,-40,40]:
  for flip in [0,-180]:
   y=o['yaw']+err+flip
   m=R.from_euler('z',y,degrees=True).as_matrix()
   best=[]
   for p in [25,10,40,55,0,-10,70]:
    for roll in [0,-15,15,-30,30,-45,45]:
     v=[-30,roll,p-p0,y-base,0,0]
     attempt(b,o,v,carry=False,servo=Setup)
     _,_,x,z=b.config
     g=o['xyz']-m@np.array([x,(.031 if k=='B' else .011)+b.lateral,0])
     g[2]=T[2]+z
     rot=m@pitch(p)@R.from_euler('x',roll,degrees=True).as_matrix()
     if all(ik.scan(t,rot[None],90)[0] for t in [g,g+[0,0,.1],g+m@[-.03,0,.085]]):
      best.append(v)
   if best: print(round(y),len(best),best[:2],flush=True)
   yield from best
if __name__=='__main__':
 b,o=setup()
 try:json.dump(list(grid(b,o)),open('results/oblique.json','w'))
 finally:b.close()
