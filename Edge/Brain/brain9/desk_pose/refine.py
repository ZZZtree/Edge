from upright import trial
from BrainDesk import Desk
from angle_rsi import attempt,detect
from concurrent.futures import ProcessPoolExecutor
import json
def job(arg):
 yaw,dz,dx=arg
 layout=[[15,10,yaw],[-145,-105,24],[145,-100,18],[-145,105,68]]
 b=Desk(layout,0)
 try:
  o=detect(b.capture(b.d),b.seed,.255,True)
  b.carry_requested=False
  res=attempt(b,o,[0,0,0,0,0,dz],True,carry=False)
  out={}
  if res['audit_ok'] and res['accept']:
   for s in [0,-10,-5,-15]:
    z=trial(b,-1,s,dx)
    out[s]=z
    if z=='upright':break
  print(json.dumps([yaw,dz,dx,res['reason'],res['audit_ok'],out]),flush=True)
 finally:b.close()
if __name__=='__main__':
 with ProcessPoolExecutor(3) as p:list(p.map(job,[(30,-2,x) for x in [0,-.005,.005,-.01,.01,-.015]]))
