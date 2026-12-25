from brain_trial import *
def grid():
 b=RGBBench(1);b.seed=601
 try:
  with (OUT/'grid.jsonl').open('w') as f:
   for x in (-100,0,100):
    for y in (-90,0,90):
     b.reset(dict(pose=[6,True,8,x,y]))
     o=b.observe(b.d)
     r=dict(x=x,y=y,obs=o,origin=b.origin.tolist())
     if o:
      p=Program(b,o,"PDBLXH")
      r.update(p.test())
      if isinstance(getattr(p,"path",None),list):r["wrist_joint"]=p.path[11][27:34].tolist()
     print(json.dumps(r),file=f,flush=True)
     print(x,y,r.get("reason"),r.get("audit_ok"),np.round(r.get("delta",[])),flush=True)
 finally:b.close()
if __name__=='__main__':grid()

