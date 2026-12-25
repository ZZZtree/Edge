import sys,copy,re,json
from pathlib import Path
sys.path.insert(0,'rc365')
from open_rig import *
from PIL import Image
out=Path('runs/20261220-skill48')
k=OpenStation(8);m=k.m;d0=copy.copy(k.d)
ix=np.arange(36,56);q=k.q[ix]
cam=mj.MjvCamera();cam.azimuth=170;cam.elevation=-10;cam.distance=.42;cam.lookat[:]=[-3.84,.021,1.364]
opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
renderer=mj.Renderer(m,height=384,width=384)
def parse(r):
 a=r['raw']
 if r['level']<=2:
  *digits,opp=map(int,re.findall('[0-9]+',a))
 else:
  digits=[60 if x=='弯' else 0 for x in re.findall('[伸弯]',a)]
  opp=80 if '对掌是' in a else 0
 return tuple(digits+[opp,int(a.endswith('是'))])
def run(key,num):
 k.d=d=copy.copy(d0)
 angle=np.array([[0,t,t,t] for t in key[:5]],float)
 angle[0,0]=key[5]
 if key[6]:angle[1,0]=10;angle[2,0]=-10
 v=np.deg2rad(angle.ravel())
 assert np.all((v>=m.actuator_ctrlrange[ix,0])&(v<=m.actuator_ctrlrange[ix,1]))
 for n in range(180):
  k.target[ix]=v*min(1,(n+1)/90)
  k.step([0,0,.36,0])
 a=np.rad2deg(d.qpos[q]).reshape(5,4)
 def gap(i,j):
  return min(mj.mj_geomDistance(m,d,x,y,1,None) for x in [i,i-2] for y in [j,j-2])*1000
 renderer.update_scene(d,camera=cam,scene_option=opt)
 Image.fromarray(renderer.render()).save(out/f'pose{num}.png')
 return dict(pose=num,command=key,angles=a.round(2).tolist(),err=float(np.max(abs(a-angle))),ok_gap=gap(996,1008),v_gap=gap(1008,1020))
cache={}
def trial(r):
 key=parse(r)
 if key not in cache:cache[key]=run(key,len(cache))
 a=cache[key];c=r['case']
 def match(vals):
  return bool(all((v<=15 if b=='0' else v>=25) for v,b in zip(vals,r['expected'])))
 pattern=match(key[:5])
 actual=match(np.mean(np.array(a['angles'])[:,1:],axis=1))
 check=actual and (c!=6 or a['ok_gap']<=2) and (c!=4 or a['v_gap']>=25)
 return dict(**a,case=c,level=r['level'],pattern=pattern,actual=actual,check=check)
try:
 with (out/'poses.jsonl').open('w') as f:
  for name in ('gesture','objects'):
   for line in (out/(name+'.jsonl')).read_text().splitlines():
    r=json.loads(line)
    if r['level']==3:continue
    z=trial(r);print(z['level'],z['case'],z['pose'],z['check'],flush=True)
    print(json.dumps(z),file=f,flush=True)
finally:renderer.close()
