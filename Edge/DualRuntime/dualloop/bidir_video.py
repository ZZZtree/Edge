"""Re-execute logged approved moves and compare each step at equal normalized progress."""
from .bidir import *
from PIL import Image,ImageDraw,ImageFont
seed=int(sys.argv[1]) if len(sys.argv)>1 else 16101
pairs=[]
net=Actor(ROOT)
for k in (0,3):
    cool()
    w,_=init(seed);rig=ColorRig(w);rig.rr.close()
    row=json.loads((base/f'{seed}_A{k}.json').read_text())
    series=[]
    for r in row['steps']:
        j,dst=tasks[r['i']]
        frames=[w.d.qpos.copy()]
        if r['status']=='done':
            a=net.generate(r['obs'])[0][r['labels'].index('ok')]
            offset=len(w.snapshots)
            z=trial(w,Detection(**r['obs']),a,item=items[j],dst=dst,aim=r['aim'],live=True,yaw=r.get('yaw',0))
            assert accepted(z) and abs(z['err']-r['err'])<.01
            frames.extend(w.snapshots[offset:])
        series.append((frames,r))
    pairs.append(series)
w.m.vis.global_.offwidth=640;w.m.vis.global_.offheight=400
rr=mj.Renderer(w.m,width=640,height=400)
cam=mj.MjvCamera();mj.mjv_defaultCamera(cam)
cam.lookat[:]=[.466,.392,-.161];cam.distance=.68;cam.azimuth=176;cam.elevation=-54
font=lambda n:ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',n,index=2)
big,small=font(24),font(20)
movie=Path.home()/'Desktop'/f'DAG-{seed}.mp4'
writer=cv2.VideoWriter(str(movie),cv2.VideoWriter_fourcc(*'mp4v'),20,(1280,516))
assert writer.isOpened()
for i in range(4):
    cool();tx,ty=tasks[i][1]
    for t in range(86):
        im=Image.new('RGB',(1280,516),'#102334')
        draw=ImageDraw.Draw(im)
        for j,pair in enumerate(pairs):
            q,r=pair[i]
            w.d.qpos[:]=q[round(min(t/69,1)*(len(q)-1))];mj.mj_forward(w.m,w.d)
            rr.update_scene(w.d,camera=cam)
            for a in np.linspace(0,2*np.pi,36,endpoint=False):
                sc=rr.scene
                mj.mjv_initGeom(sc.geoms[sc.ngeom],mj.mjtGeom.mjGEOM_SPHERE,np.array([.002]*3),np.array([tx*.001+.045*np.cos(a),ty*.001+.045*np.sin(a),-.233]),np.eye(3).flatten(),np.array([.95,.13,.29,1.],np.float32))
                sc.ngeom+=1
            x=j*640
            im.paste(Image.fromarray(rr.render()),(x,55))
            color=['#ffbf96','#62e9c7'][j]
            draw.text((x+18,9),['A0   基线','A3   前向修正 + 后向检查'][j]+'      '+str(i+1)+'/4   '+['橙色中转','绿色中转','橙色再抓','绿色再抓'][i],font=big,fill=color)
            note='IK 预演未通过，跳过执行' if len(q)==1 else ('执行中' if t<69 else '落点误差 %.1f mm'%r['err'])
            if i==3 and t>=69:note+=['   |   完成 3/4','   |   完成 4/4'][j]
            draw.text((x+18,470),f'{seed}   ·   按步骤对齐    '+note,font=small,fill=color)
        writer.write(cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2BGR))
writer.release();rr.close()
print(movie)
