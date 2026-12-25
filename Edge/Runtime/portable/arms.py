from robots.marvin.adapter import MODEL
from pathlib import Path
import mujoco as mj,numpy as np,json
out=Path(__file__).parent/'results'
m=mj.MjModel.from_xml_path(str(MODEL))
d=mj.MjData(m)
mj.mj_forward(m,d)
start=d.qpos.copy()
ids=[m.actuator(s+'_arm_joint4').id for s in ['l','r']]
def pos():
 return [d.joint(s+'_arm_joint4').qpos[0] for s in ['l','r']]
m.vis.global_.offwidth=720;m.vis.global_.offheight=540
from PIL import Image
with mj.Renderer(m,width=720,height=540) as renderer:
 for k in range(601):
  if k in [0,600]:
   renderer.update_scene(d)
   Image.fromarray(renderer.render()).save(out/f'arms{k}.jpg')
  if k==600:break
  d.ctrl[:]=start[m.jnt_qposadr[m.actuator_trnid[:,0]]]+d.qfrc_bias[m.jnt_dofadr[m.actuator_trnid[:,0]]]/m.actuator_gainprm[:,0]
  d.ctrl[ids]+=min(k/300,1)*np.array([-.12,.12])
  mj.mj_step(m,d)
  assert np.isfinite(d.qpos).all() and d.time>k*.001
r=dict(target=[-.12,.12],measured=pos(),time=d.time,max_abs=float(abs(d.qpos).max()))
print(r)
(out/'arms.json').write_text(json.dumps(r))
