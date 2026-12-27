from env7 import *
from infer7 import choose
from dualloop.rgb_scheduler import edge
def run(i,offset):
 w=setup(i,2,span=10,rgb=True); rig=ColorRig(w)
 o=detect(rig.snap()[0])['t0'];src,a,b,y=prepare(w,['t0'],{'t0':o})['t0']
 x=o.x
 if offset:a=__import__('dualloop.rgb_actions',fromlist=['build']).build(w,x,y+abs(o.y)+offset,0)
 def send(q):w.cmd[:]=q;w.step()
 p=Player(w,w.home,send,False);p.control=SimpleNamespace(check=lambda:None)
 p.blend({src:a[15],1-src:b[15]},1300)
 p.move({src:(a,150,0)},900);p.fingers([src]);p.move({src:(a,0,90)},700)
 q=knots(w,src,p.q[src,:7],x,y+abs(o.y)+offset,90,-abs(o.y))
 views=[rig.snap()[0]]
 for v in sample(q,choose(x,abs(o.y),len(q)-1,'ppo')):
  w.cmd[1,:7]=v;w.step()
 views.append(rig.snap()[0])
 rig.rr.close()
 print(i,offset,w.pos('t0'),flush=True)
for i in (8203,8500,8202,8502):run(i,float(sys.argv[1]))
