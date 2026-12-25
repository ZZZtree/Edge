import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path('runs/20261220-skill48')
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'guarded_steps.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result

from open_rig import *
import copy
from PIL import Image
k=OpenStation(8);m=k.m;d0=copy.copy(k.d)
init=k.target.copy()
cam=mj.MjvCamera();cam.azimuth=-88;cam.elevation=-15;cam.distance=.69;cam.lookat[:]=[-4,0,1.065];cam.distance=.87
opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
render=mj.Renderer(m,height=384,width=512)
def photo(c,tag):
 render.update_scene(k.d,camera=cam,scene_option=opt)
 Image.fromarray(render.render()).save(out/f'guard{c}_{tag}.png')
def rows(n):return [json.loads(a) for a in (out/(n+'.jsonl')).read_text().splitlines()]
questions=rows('split')
def episode(c,name,half,rot):
 k.d=d=copy.copy(d0);k.target=init.copy()
 bid=m.body(name).id
 def setobj(id,xyz,quat):
  q=d.joint(m.body(id).jntadr[0]);q.qpos[:]=[*xyz,*quat];q.qvel[:]=0
 setobj(m.body('piece3').id,[-2.425,0,.985],[1,0,0,0])
 setobj(bid,[-4,0,.905+half+.0003],[.70710678,0,0,.70710678] if rot else [1,0,0,0])
 mj.mj_forward(m,d)
 for _ in range(65):k.step([0,0,.36,0])
 z0=float(d.xpos[bid,2]);photo(c,'start')
 def contacts():
  hits=set()
  for ct in d.contact:
   a,b=m.geom_bodyid[ct.geom]
   if m.body_rootid[b]==bid:a,b=b,a
   if m.body_rootid[a]==bid and m.body(b).name.startswith(('l_','r_')):hits.add(m.body(b).name[0])
  return sorted(hits)
 def query(j,obs):
  r=questions[6+j]
  u='目标：拿起物品并保持。当前状态：'+obs
  return ask(10,10*c+j,r['system'],u,r['grammar'],r['expected'])
 expected=[];chosen=[]
 def check(j,obs):
  expected.append(questions[6+j]['expected']);chosen.append(query(j,obs))
  if chosen[-1]!=expected[-1]:
   raise ValueError((expected,chosen))
 pose=np.array([0,.36])
 def move(a,z,n):
  nonlocal pose
  for t in range(1,n+1):
   v=t/n;v=v*v*(3-2*v)
   val,h=pose*(1-v)+np.array([a,z])*v
   lo=min(41,int(val));k.target[k.arms]=k.path[lo]+(val-lo)*(k.path[lo+1]-k.path[lo])
   k.step([0,0,h,0])
  pose=np.array([a,z])
 check(0,'手离目标较远，手指张开')
 move(0,0,320)
 check(1,'手已靠近物体两侧但还没闭合')
 move(20,0,355)
 # Read physical contacts as part of closing, independent of model output.
 hits=contacts()
 photo(c,'close')
 held=[];rise=[]
 if len(hits)==2:
  check(3,'夹持接触已确认，物体还在桌面')
  move(42,0,315)
  z=float(d.xpos[bid,2]-z0)
  if z>=.095 and len(contacts())==2:check(4,'已握住并达到10厘米高度')
  for _ in range(100):
   k.step([0,0,0,0]);rise.append(float(d.xpos[bid,2]-z0));held.append(len(contacts())==2)
  photo(c,'hold')
 elif not hits:
  try:check(5,'检查发现没有接触到物体，手已经闭合')
  except ValueError:print('RECOVERY_OPEN',c,flush=True)
  move(0,0,220)
  photo(c,'reopen')
 return dict(case=c,name=name,z0=z0,contact=hits,min_mm=min(rise,default=0)*1000,max_mm=max(rise,default=0)*1000,hold=sum(held),ok=bool(rise and sum(held)>=95 and .09<=min(rise)<=max(rise)<=.11),expected=expected,chosen=chosen)
try:
 with (out/'guarded.jsonl').open('w') as log:
  for c,p in enumerate([('distr_counter_1_main',.101945,False),('drawer_obj_main',.027969,True),('distr_counter_2_main',.015659,False),('piece0',.08,False)]):
   try:a=episode(c,*p)
   except ValueError as err:a=dict(case=c,ok=False,rejected=str(err))
   print(json.dumps(a,ensure_ascii=False),file=log,flush=True);print(a,flush=True)
finally:
 render.close();f.close();s.close();x.close()
