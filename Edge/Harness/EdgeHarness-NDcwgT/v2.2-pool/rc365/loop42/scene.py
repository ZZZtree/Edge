from pathlib import Path
import numpy as np,mujoco as mj,time,yaml,json,sys,runpy
from concurrent.futures import ThreadPoolExecutor
base=Path('rc365/belt_ref')/'ruabench'
Clock=runpy.run_path(str(base/'core/clock.py'))['SimulationClock']
cfg=yaml.safe_load((base/'task/config/target_selection/pick_parcel_single/task.yaml').read_text())['parameters']
speed=cfg['belt_speed_m_s']
xml='<mujoco><option timestep=".002" integrator="implicitfast" cone="elliptic" impratio="10"/><worldbody><body pos="0 0 -.02"><joint type="slide" axis="0 1 0"/><geom type="box" size=".12 1 .02" mass="100"/></body><geom type="box" pos=".3 0 -.02" size=".10 .10 .02"/>'
for y in [-.18,0,.18]:
 xml+=f'<body pos="0 {y} .021"><freejoint/><geom type="box" size=".02 .02 .02" mass=".05" friction="2 .01 .001"/></body>'
act=''
for i in range(2):
 xml+='<body>'
 for j,axis in enumerate(['1 0 0','0 1 0','0 0 1']):
  xml+=f'<joint name="j{i}{j}" type="slide" axis="{axis}" damping="40"/>'
  act+=f'<position joint="j{i}{j}" kp="5000"/>'
 xml+='<geom type="box" size=".006 .019 .018" mass=".1" friction="2 .01 .001"/></body>'
m=mj.MjModel.from_xml_string(xml+'</worldbody><actuator>'+act+'</actuator></mujoco>')
def fingers(x,y,z,g):return np.array([x-g,y,z,x+g,y,z])
parts=['一号包裹','二号包裹','三号包裹'];goal='把二号包裹放进收纳槽'
