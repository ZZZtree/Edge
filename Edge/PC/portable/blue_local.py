from blue import *
from concurrent.futures import ProcessPoolExecutor
def work(i):
 b=Desk(layout,1)
 b.carry_requested=False
 try:
  o=detect(b.capture(b.d),b.seed,.255,True)
  b.elbow_search=True
  with open('results/box%d.txt'%i,'w') as f:
   for v in [[-30,r,p,y,0,z] for y in (0,-10,-20,8) for r in (0,-15,-30,-45,15) for p in (0,-10,10) for z in (-2,1)][i::6]:
    saved=b.d
    r=attempt(b,o,v,True,hand='A',carry=False)
    print(v,r["reason"],r["audit_ok"],file=f,flush=True)
    if r['accept'] and r['audit_ok']:
     for sign in [-1,1]:
      for spin in [0,20,-20]:
       status=trial(b,sign,spin,0)
       print(sign,spin,status,file=f,flush=True)
       if status=='upright':return
    b.d=saved
 finally:b.close()
if __name__=='__main__':
 with ProcessPoolExecutor(6) as p:list(p.map(work,range(6)))
