from pathlib import Path
import json,sys
sys.path.insert(0,'rc365/skill51')
from station import Station,build,np,mj,tip
out=Path(__file__).parent/'results'
m=build(2)
def test(row,requested):
 delta=np.array(row['expected'])
 # Shift the object by the XY target; Z is a requested clearance offset.
 a=Station(m,2,[-140,-22,102],delta[:2]);d=a.d
 def measure():
  mj.mj_forward(m,d)
  return np.array([d.xpos[m.body('r_arm_link7').id],(d.geom_xpos[tip(m,d,0)]+d.geom_xpos[tip(m,d,1)])/2])*1000
 p=measure();target=p+delta
 a.move(300,requested);at=measure()
 a.move(150);settled=measure()
 err=lambda xyz:np.linalg.norm(xyz-target,axis=1).round(4).tolist()
 return dict(case=row['case'],expected=delta.tolist(),cmd=requested,arrival=err(at),settled=err(settled),desk=a.desk)
data=[json.loads(r) for r in (out/'reason.jsonl').read_text().splitlines()]
with (out/'reach.jsonl').open('w') as f:
 for l in [0,1,2]:
  for row in data:
   if row['level']!=max(1,l):continue
   cmd=row['expected'] if not l else list(map(int,row['raw'].split()))
   r=test(row,cmd);r['level']=l
   print(json.dumps(r),file=f,flush=True);print(l,r['case'],r['settled'],flush=True)
