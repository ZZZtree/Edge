from .tidy import DATA,setup,mj,np,json
from .tidy_gui import rings
from PIL import Image,ImageDraw,ImageFont
import cv2,sys
from pathlib import Path
root=DATA/sys.argv[1]
seed=int(sys.argv[2])
path=Path.home()/'Desktop'/'Edge-DAG.mp4'
w=setup(seed,2,span=15,rgb=True)
w.m.vis.global_.offwidth=800;w.m.vis.global_.offheight=480
rr=mj.Renderer(w.m,width=800,height=480)
cam=mj.MjvCamera();mj.mjv_defaultCamera(cam)
cam.lookat[:]=[.486,0,-.112];cam.distance=1.29;cam.azimuth=180;cam.elevation=-57
font=lambda n:ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',n,index=2)
big,mid,small=map(font,[32,26,21])
def load(i):
    p=root/f'{seed}-occluded-{i}'
    r=json.loads((p/'result.json').read_text())
    return np.load(p/'replay.npz')['q'],r,{e['label']:e['tick'] for e in reversed(r['events'])}
runs=[load(i) for i in [0,1]]
assert runs[0][1]['error']=='missing at destination p00'
assert all(a[1] for a in runs[1][1]['scores'].values())
def stage(i,t,ticks):
    if t<ticks['p00_done']:return '故障注入   /   左手漏抓，右手正常整理'
    if i==0:return '已中止   /   首次补抓定位失败，画面冻结'
    for label,text in [('t1_done','完成   /   六件落点均通过仿真验收'),('t1_recheck','双臂交接   /   左手递给右手'),('t0_recheck','解除依赖   /   右手递给左手'),('p10_recheck','恢复依赖   /   左手整理第二件蓝柱'),('p00_resume','回补   /   重新定位并抓取第一件蓝柱')]:
        if label in ticks and t>=ticks[label]:return text
    return '挂起蓝柱   /   右手先整理第二件绿柱'
writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),12.5,(1600,680))
assert writer.isOpened()
cache={}
for f in list(range(0,len(runs[1][0]),2))+[len(runs[1][0])-1]*22:
    canvas=Image.new('RGB',(1600,680),'#101e2d')
    draw=ImageDraw.Draw(canvas)
    for i,(frames,r,ticks) in enumerate(runs):
        j=min(f,len(frames)-1)
        x=i*800
        color=['#ffb594','#65e1c1'][i]
        draw.text((x+26,16),['原流程   /   失败即停','动态 DAG   /   独立任务优先'][i],font=big,fill=color)
        draw.text((x+656,24),f'{(j+1)*.04:05.2f} s',font=mid,fill='white')
        if cache.get(i,(-1,))[0]!=j:
            w.d.qpos[:]=frames[j];mj.mj_forward(w.m,w.d)
            rr.update_scene(w.d,camera=cam);rings(rr.scene,w.goals)
            cache[i]=(j,Image.fromarray(rr.render()))
        canvas.paste(cache[i][1],(x,76))
        draw.text((x+26,570),stage(i,(j+1)*40,ticks),font=mid,fill=color)
    draw.line((799,0,799,621),fill='#42607a',width=3)
    draw.text((26,629),f'MuJoCo    /    种子 {seed}    ·    ±15 mm    /    红圈为目标区    /    控制使用 RGB，回放使用外部视角    /    首次补抓定位不可用（注入）',font=small,fill='#b5cde1')
    writer.write(cv2.cvtColor(np.asarray(canvas),cv2.COLOR_RGB2BGR))
writer.release();rr.close()
print(path,path.stat().st_size)
