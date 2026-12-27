import numpy as np,cv2,os,json,time,sys
import mujoco as mj
from scipy.optimize import linear_sum_assignment
from pathlib import Path
C=Path(os.environ['C']);cv2.setNumThreads(1)
def model(n,kind):
 xml='<mujoco><option timestep=".001" gravity="0 0 -9.81" iterations="50"/><default><geom rgba=".92 .95 1 1" friction="1.4 .005 .0001" solref=".004 1"/></default><worldbody><light pos="0 0 1.4" dir="0 0 -1"/><camera name="top" pos="0 0 .85" fovy="38"/><geom type="plane" size="1 1 .1" rgba=".08 .09 .11 1"/>'
 for i in range(n):
  xml+=f'<body name="c{i}"><freejoint/>'
  if kind=='box':
   xml+='<geom type="box" size=".037 .037 .003" pos="0 0 .087" mass=".015"/>'
   for j in range(4):
    a=j*np.pi/2
    xml+=f'<geom type="box" size=".002 .036 .042" pos="{.035*np.cos(a)} {.035*np.sin(a)} .042" euler="0 0 {90*j}" mass=".005"/>'
  else:
   xml+='<geom type="cylinder" size=".037 .003" pos="0 0 .087" mass=".015"/>'
   for j in range(16):
    a=j*np.pi/8
    xml+=f'<geom type="box" size=".002 .007 .042" pos="{.035*np.cos(a)} {.035*np.sin(a)} .042" euler="0 0 {22.5*j}" mass=".00125"/>'
  xml+='</body>'
 xml+='<body name="ball"><freejoint/><geom type="sphere" size=".013" mass=".01" rgba="1 .03 .03 1"/></body>'
 for j in range(2):
  xml+=f'<body name="pad{j}" pos="0 0 0"><joint type="slide" axis="1 0 0" damping="8"/><joint type="slide" axis="0 1 0" damping="8"/><joint type="slide" axis="0 0 1" damping="8"/><geom type="box" mass=".06" size=".022 .006 .024" rgba=".1 .65 .95 1"/></body>'
 return mj.MjModel.from_xml_string(xml+'</worldbody></mujoco>')
def draw(m,d,r,xy,ball):
 for i,p in enumerate(xy):d.qpos[i*7:i*7+3]=[*p,.0002]
 d.qpos[7*len(xy):7*len(xy)+3]=[*ball,.0131]
 d.qpos[-6:]=[1,0,.2,1,0,.2];mj.mj_forward(m,d);r.update_scene(d,camera='top')
 return r.render().copy()
def get(im):
 a=im.astype(int);return (a.min(2)>132).astype('uint8')
def centers(im):
 _,_,s,c=cv2.connectedComponentsWithStats(get(im))
 return c[1:][s[1:,4]>300]
def slots(n):return np.column_stack(((np.arange(n)-(n-1)/2)*.146,np.zeros(n)))
def pick(m,n,idx,which,offset):
 d=mj.MjData(m);xy=slots(n)
 for i,p in enumerate(xy):d.qpos[7*i:7*i+3]=[*p,.0002]
 d.qpos[7*n:7*n+3]=[*xy[which],.0131]
 x=xy[idx,0]+offset
 for t in range(850):
  z=.155-.103*min(t/210,1)+.112*np.clip((t-400)/330,0,1)
  gap=.063-.0208*np.clip((t-210)/170,0,1)
  ref=np.array([x,-gap,z,x,gap,z])
  if t==0:d.qpos[-6:]=ref
  d.qfrc_applied[-6:]=4500*(ref-d.qpos[-6:])-21*d.qvel[-6:]+[0,0,.589,0,0,.589]
  mj.mj_step(m,d)
  if d.warning.number.any():raise RuntimeError('unstable')
 return [round(float(d.qpos[7*i+2]*1000),2) for i in range(n+1)]
if __name__=='__main__':
 m=model(3,'cup');d=mj.MjData(m)
 with mj.Renderer(m,width=384,height=256) as r:
  im=draw(m,d,r,slots(3),[0,0]);print(im.max(),centers(im)[:6])
 for kind in ['cup','box']:
  m=model(3,kind);print(kind,pick(m,3,1,1,.001),pick(m,3,0,2,.001))
