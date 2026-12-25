from motion.marvin import *
from pathlib import Path
import xml.etree.ElementTree as ET,json
def detour(a,start,end,s,seed=201):
 direct=a.path(start,end)
 if not a.check(direct):return direct
 rng=np.random.default_rng(seed)
 ix=a.m.jnt_qposadr[a.ids[s]]
 for _ in range(120):
  mid=(start+end)/2
  mid[ix]+=rng.uniform(-.75,.75,7)
  if a.check([mid]):continue
  first=a.path(start,mid)
  if a.check(first):continue
  last=a.path(mid,end)
  if not a.check(last):return np.vstack([first,last[1:]])
 raise RuntimeError('no detour')
def test():
 a=Marvin()
 start=a.home.copy();end=start.copy()
 end[28]=-1.35
 a.fk((start+end)/2);p=a.pose('r')[0]
 def obstacle(root):
  ET.SubElement(root.find('worldbody'),'geom',name='obstacle',type='sphere',size='.055',pos=' '.join(map(str,p)))
  for s in 'lr':ET.SubElement(root.find('contact'),'exclude',body1=s+'_arm_link0',body2=s+'_arm_link1')
 a=Marvin(obstacle)
 m=a.m;ix=m.jnt_qposadr[m.actuator_trnid[:,0]]
 for j in a.arm:
  u=m.actuator(m.joint(j).name).id
  m.actuator_gainprm[u,0]=400;m.actuator_biasprm[u,1:3]=[-400,-22]
  m.dof_armature[m.jnt_dofadr[j]]=.03
 fail=a.check(a.path(start,end))
 assert fail
 path=detour(a,start,end,'r')
 assert not a.check(path)
 d=mj.MjData(m);mj.mj_forward(m,d)
 for q in np.vstack([path.repeat(8,axis=0),np.tile(end,(500,1))]):
  d.ctrl[:]=q[ix]+d.qfrc_bias[m.jnt_dofadr[m.actuator_trnid[:,0]]]/m.actuator_gainprm[:,0]
  mj.mj_step(m,d)
  assert not a.contacts(d) and not d.warning.number.any()
 result=dict(blocked=fail,samples=len(path),seconds=d.time,end_rad=float(max(abs(d.qpos[27:34]-end[27:34]))))
 print(result)
 Path('results/detour.json').write_text(json.dumps(result))
if __name__=='__main__':test()

