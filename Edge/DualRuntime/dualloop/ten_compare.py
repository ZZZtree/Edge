from .tidy import DATA,setup,mj,np,json
from .tidy_gui import rings
from PIL import Image,ImageDraw,ImageFont
import cv2,sys
from pathlib import Path
root=DATA/sys.argv[1]
seed=int(sys.argv[2])
path=Path.home()/'Desktop'/'Edge-Compare-10.mp4'
w=setup(seed,2,span=8,rgb=True,stations=(360,450,540,630))
w.m.vis.global_.offwidth=800;w.m.vis.global_.offheight=480
rr=mj.Renderer(w.m,width=800,height=480)
cam=mj.MjvCamera();mj.mjv_defaultCamera(cam)
cam.lookat[:]=[.486,0,-.112];cam.distance=1.29;cam.azimuth=180;cam.elevation=-57
font=lambda n:ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',n,index=2)
big,mid,small=map(font,[32,26,21])
def load(i):
    p=root/f'{seed}-{sys.argv[3]}-{i}'
    r=json.loads((p/'result.json').read_text())
    return np.load(p/'replay.npz')['q'],r,{e['label']:e['tick'] for e in reversed(r['events'])}
runs=[load(i) for i in [2,1]]
def stage(i,t,ticks):
    r=runs[i][1]
    if t<ticks['p00_done']:return '左手漏抓   /   首次补抓定位不可用'
    if i==0 and t<r['sim']*1000-40:
        if t<12300:return '重新定位   /   立即回补蓝柱'
        if t<30750:return '恢复原顺序   /   双手整理剩余短柱'
        if t<42358:return '链 A   /   右手递给左手'
        return '链 B   /   左手递给右手'
    if t>=round(r['sim']*1000)-40:
        count=json.loads((root/f'{seed}-{sys.argv[3]}-{2 if i==0 else 1}'/'audit.json').read_text())['items']
        suffix='落点未确认，停止' if r.get('error')=='unverified landing t0' else ('中止' if r.get('error') else '完成')
        return f"{suffix}   /   {count} 件达标，共 10 件"
    key,stage=[e['label'].split('_') for e in r['events'] if e['tick']<=t and e['label']!='initial'][-1]
    if key.startswith('t'):
        return ['链 A   /   右手递给左手','链 B   /   左手递给右手'][int(key[1])]
    if key=='p00':return '链 A   /   回补第一件蓝柱，重新定位'
    if key=='p10':return '链 A   /   恢复第二件蓝柱'
    return '挂起第一件蓝柱   /   继续整理独立目标'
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
        draw.text((x+26,16),['立即重试   /   原顺序','动态 DAG   /   独立任务优先'][i],font=big,fill=color)
        draw.text((x+656,24),f'{(j+1)*.04:05.2f} s',font=mid,fill='white')
        if cache.get(i,(-1,))[0]!=j:
            w.d.qpos[:]=frames[j];mj.mj_forward(w.m,w.d)
            rr.update_scene(w.d,camera=cam);rings(rr.scene,w.goals)
            cache[i]=(j,Image.fromarray(rr.render()))
        canvas.paste(cache[i][1],(x,76))
        draw.text((x+26,570),stage(i,(j+1)*40,ticks),font=mid,fill=color)
    draw.line((799,0,799,621),fill='#42607a',width=3)
    draw.text((26,629),f'MuJoCo    /    种子 {seed}    ·    ±8 mm    /    红圈为目标区    /    控制使用 RGB，回放使用外部视角    /    首次补抓定位不可用（注入）',font=small,fill='#b5cde1')
    writer.write(cv2.cvtColor(np.asarray(canvas),cv2.COLOR_RGB2BGR))
writer.release();rr.close()
print(path,path.stat().st_size)
