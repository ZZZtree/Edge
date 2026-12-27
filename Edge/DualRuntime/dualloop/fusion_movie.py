"""Replay of the first paired improvement, including the simple geometric baseline."""
from .fusion_sim import make,trial,ACTIONS,DATA,cv2,np,mj,json
from .fusion_features import Ranker
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
seed=13161
root=DATA/'fusion_rank1'
w,o=make(seed)
order,_,_=Ranker(root).predict(vars(o),ACTIONS)
assert order[0]==2
pairs=[trial(w,o,ACTIONS[i],save=True) for i in [0,2]]
assert pairs[0][0]['ok']==0 and pairs[1][0]['ok']==1
print(pairs[0][0],pairs[1][0])
w.m.vis.global_.offwidth=704;w.m.vis.global_.offheight=456
rr=mj.Renderer(w.m,width=704,height=456)
cam=mj.MjvCamera();mj.mjv_defaultCamera(cam)
cam.lookat[:]=[.445,.444,-.156];cam.distance=.66;cam.azimuth=176;cam.elevation=-44
font=lambda n:ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',n,index=2)
big,small=font(26),font(21)
path=Path.home()/'Desktop'/'Fusion-first.mp4'
out=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),25,(1408,592))
assert out.isOpened()
end=max(len(q) for r,q in pairs)
for t in range(end+45):
    im=Image.new('RGB',(1408,592),'#102334')
    draw=ImageDraw.Draw(im)
    for j,(r,q) in enumerate(pairs):
        w.d.qpos[:]=q[min(t,len(q)-1)];mj.mj_forward(w.m,w.d)
        rr.update_scene(w.d,camera=cam)
        for a in np.linspace(0,2*np.pi,36,endpoint=False):
            sc=rr.scene
            mj.mjv_initGeom(sc.geoms[sc.ngeom],mj.mjtGeom.mjGEOM_SPHERE,np.array([.002]*3),np.array([.435+.045*np.cos(a),.545+.045*np.sin(a),-.233]),np.eye(3).flatten(),np.array([.95,.13,.29,1.],np.float32))
            sc.ngeom+=1
        x=j*704
        im.paste(Image.fromarray(rr.render()),(x,62))
        color=['#ffbf96','#62e9c7'][j]
        draw.text((x+22,9),['默认抓点   /   高度偏移 0 mm','融合网络首选 ＝ 固定降低 5 mm'][j],font=big,fill=color)
        note='预演中' if t<len(q)-1 else ('落点合格' if r['ok'] else '未通过验收')
        draw.text((x+22,531),f"MuJoCo  ·  {seed}     {min(t+1,len(q))*.04:.2f} s     {note}    红圈为目标区",font=small,fill=color)
    out.write(cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2BGR))
out.release();rr.close();print(path)
