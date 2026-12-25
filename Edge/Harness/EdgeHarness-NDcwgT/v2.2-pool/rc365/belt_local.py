from pathlib import Path
import numpy as np,mujoco as mj,time,yaml,json,sys,runpy
from concurrent.futures import ThreadPoolExecutor
base=Path(sys.argv[1] if len(sys.argv)>1 else '/dev/shm/ehrua')/'ruabench'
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
def trial(x,mode,pool):
 if x:x.reset(mode)
 d=mj.MjData(m);d.ctrl[:]=d.qpos[-6:]=fingers(0,0,.13,.05)
 def step():
  d.qvel[0]=speed;mj.mj_step(m,d)
 for i in range(50):step()
 clock=Clock(mode='realtime',time_scale=1)
 def infer():
  if x:
   x.plan(goal,parts,['收纳']);return x.metrics[-1]['raw']
  return '二号包裹→收纳槽'
 lag=[];peak=0;hold=0;idx=1
 def tick():
  step()
  if x:
   dt=clock.deadline_for(d.time-.1)-time.perf_counter()
   if dt>0:time.sleep(dt)
   lag.append(1000*(time.perf_counter()-clock.deadline_for(d.time-.1)))
 clock.start(time.perf_counter());future=pool.submit(infer)
 while not future.done() or (not x and d.time<.9):tick()
 action=future.result();delay=d.time-.1
 if action!='二号包裹→收纳槽':return dict(mode=mode,action=action,ok=False)
 y=d.qpos[9];start=d.ctrl.copy()
 for seconds,target in [(.3,fingers(0,y+speed*.3,.021,.05)),(.14,fingers(0,y+speed*.44,.021,.024)),(.35,fingers(0,y+.01,.14,.024)),(.7,fingers(.3,0,.14,.024)),(.35,fingers(.3,0,.03,.024)),(.12,fingers(.3,0,.03,.05)),(.5,fingers(.3,0,.14,.05))]:
  n=round(seconds/.002)
  for i in range(n):
   u=(i+1)/n;d.ctrl[:]=start+(target-start)*(u*u*(3-2*u));tick()
   a,b,z=d.qpos[8:11];peak=max(peak,z)
   hold=hold+.002 if abs(a-.3)<.078 and abs(b)<.078 and abs(z-.02)<.002 and d.ctrl[3]-d.ctrl[0]>.08 else 0
  start=target
 return dict(mode=mode,action=action,plan_ms=x.metrics[-1]['ms'] if x else None,shift_mm=round((y-.0011)*1000,2),peak_mm=round(peak*1000,2),xyz=d.qpos[8:11].tolist(),hold=round(hold,3),lag99_ms=round(float(np.percentile(lag,99)),2) if lag else None,ok=bool(peak>.1 and hold>=cfg['required_dwell_s']))
x=None
if '--live' in sys.argv:
 from speechmanager import Managed
 x=Managed()
try:
 with ThreadPoolExecutor(1) as pool:
  if x:x.plan(goal,parts,['收纳'])
  for mode in ([0,2,2,0] if x else [0]):print('BELT',json.dumps(trial(x,mode,pool)),flush=True)
finally:
 if x:x.close()
