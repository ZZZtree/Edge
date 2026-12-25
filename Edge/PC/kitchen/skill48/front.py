import sys,copy,re,json
from pathlib import Path
sys.path.insert(0,'rc365')
from open_rig import *
from PIL import Image
out=Path('runs/20261220-skill48')
k=OpenStation(8);m=k.m;d0=copy.copy(k.d)
ix=np.arange(36,56);q=k.q[ix]
cam=mj.MjvCamera();cam.azimuth=8;cam.elevation=-22;cam.distance=.42;cam.lookat[:]=[-3.84,.021,1.364]
opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
renderer=mj.Renderer(m,height=384,width=384)

for g,b in enumerate(m.geom_bodyid):
 if not m.body(b).name.startswith('r_'):m.geom_group[g]=3
m.vis.map.znear=.0004
records={a['pose']:np.array(a['angles']).ravel() for a in map(json.loads,(out/'poses.jsonl').read_text().splitlines())}
v=np.zeros(20);v[:8]=[45,30,30,30,0,60,60,60];records[99]=v
for num,angles in records.items():
 k.d.qpos[q]=np.deg2rad(angles)
 mj.mj_forward(m,k.d)
 renderer.update_scene(k.d,camera=cam,scene_option=opt)
 Image.fromarray(renderer.render()).save(out/f'front{num}.png')
renderer.close()
