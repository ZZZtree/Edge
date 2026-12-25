from pathlib import Path
import json, sys
import numpy as np
import mujoco as mj
from robots.marvin import adapter as robot
out=Path(__file__).parent/'results'
m=mj.MjModel.from_xml_path(str(robot.MODEL))
d=mj.MjData(m)
mj.mj_forward(m,d)
info=robot.describe()
assert m.nu==56
info['joint_state']={j:dict(range=m.joint(j).range.tolist(),axis=m.joint(j).axis.tolist(),q=float(d.joint(j).qpos[0])) for j in info['joints']}
info['arms']={}
for side,sign in [('l',1),('r',-1)]:
    ids=[m.joint(f'{side}_arm_joint{i}').qposadr[0] for i in range(1,8)]
    p=d.body(side+'_arm_link7').xpos.copy()
    test=mj.MjData(m)
    test.qpos[ids]=np.array([.08,.1,.05,-.15,.06,.03,0])*sign
    mj.mj_forward(m,test)
    delta=np.linalg.norm(test.body(side+'_arm_link7').xpos-p)
    assert delta>.001
    info['arms'][side]=dict(q_indices=list(map(int,ids)),fk_displacement_m=delta)
(out/'body.json').write_text(json.dumps(info,indent=2))
print(info['arms'])
sys.path.insert(0,str(Path.home()/'MotionRuntime/grasp13'))
import sim
records=[]
for i in [1,3,4,13]:
    c,models=sim.shapes(i)
    cam=sim.Camera(models[0])
    try:
        for pose in sim.poses(i,c):
            a=sim.prepare(i,c,models[0],pose)
            xyz,bb,_=cam.read(a,None)
            records.append(dict(i=i,g=pose[0],bb=bb,truth=(a.d.xpos[a.b]*1000).tolist(),height=np.mean([x[1] for x in cam.dims[:2]])))
    finally:cam.close()
# orthographic view coordinates are centered and scaled to mm by Camera.read
fit=[r for r in records if r['i'] in [1,4] and all(r['bb'])]
X=np.array([r['truth']+[1] for r in fit])
assert np.linalg.matrix_rank(X)==4
A=np.linalg.lstsq(X,np.array([np.ravel(r['bb']) for r in fit]),rcond=None)[0].T
for r in records:
    valid=np.repeat([b!=None for b in r['bb']],2)
    B=A[valid]
    y=np.array([v for b in r['bb'] if b for v in b])
    r['xyz']=np.linalg.lstsq(B[:,:3],y-B[:,3],rcond=None)[0].tolist()
    r['err']=np.linalg.norm(np.subtract(r['xyz'],r['truth']))
print('fit',len(fit),'held out median',np.median([r['err'] for r in records if r['i'] in [3,13]]))
(out/'views.json').write_text(json.dumps(dict(A=A.tolist(),records=records)))
