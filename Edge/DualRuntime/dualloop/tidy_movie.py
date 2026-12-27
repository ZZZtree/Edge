from .tidy import *
from PIL import Image,ImageFont,ImageDraw
import cv2
from pathlib import Path
base=DATA/'tidy5'/'42-2-0'
r=json.loads((base/'result.json').read_text())
frames=np.load(base/'replay.npz')['q']
w=setup(42,2)
w.m.vis.global_.offwidth=960;w.m.vis.global_.offheight=540
rr=mj.Renderer(w.m,width=960,height=540)
cam=mj.MjvCamera();mj.mjv_defaultCamera(cam)
cam.lookat[:]=[.49,0,-.12];cam.distance=1.27;cam.azimuth=180;cam.elevation=-54
font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',22,index=2)
path=base/'tidy.mp4'
writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),12.5,(960,600))
assert writer.isOpened()
stages=[e['tick'] for e in r['trace'] if e['label'] in ['placed0','placed1','t0_done','t1_done']]
for i in range(0,len(frames),2):
    w.d.qpos[:]=frames[i];mj.mj_forward(w.m,w.d);rr.update_scene(w.d,camera=cam)
    scene=rr.scene
    for key,(x,y,_,_) in w.items.items():
        Y=np.sign(y)*(545 if key.startswith('p') else -100)
        for t in np.linspace(0,2*np.pi,24,endpoint=False):
            pos=np.array([x+45*np.cos(t),Y+45*np.sin(t),-233])*.001
            mj.mjv_initGeom(scene.geoms[scene.ngeom],mj.mjtGeom.mjGEOM_SPHERE,np.array([.003]*3),pos,np.eye(3).flatten(),np.array([.95,.13,.29,1.],np.float32))
            scene.ngeom+=1
    im=Image.new('RGB',(960,600),'#102331')
    im.paste(Image.fromarray(rr.render()))
    n=sum((i+1)*40>t for t in stages)
    label=['双手并行整理第一对短柱','双手并行整理第二对短柱','右手递给左手，左手放置','左手递给右手，右手放置','六件落桌，复核目标区'][n]
    ImageDraw.Draw(im).text((23,553),f'MuJoCo    /    {(i+1)*.04:05.2f} s        {label}        红圈为中心目标区',font=font,fill='#bcf8ee')
    writer.write(cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2BGR))
writer.release();rr.close()
v=cv2.VideoCapture(str(path));count=0
while v.read()[0]:count+=1
assert count==(len(frames)+1)//2
dest=Path.home()/'Desktop'/'Edge-六件台面整理-双向交接.mp4'
if not dest.exists():dest.write_bytes(path.read_bytes())
print(count,dest,path.stat().st_size)
