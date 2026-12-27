"""Replay captured simulation coordinates only. Recolor for contrast."""
from .dual_world import Dual,np,Path,sys,mj,json
from PIL import Image,ImageDraw,ImageFont
import subprocess
def main(out):
 root=out/'pc'
 records={r['key']:r for r in map(json.loads,(root/'results.jsonl').read_text().splitlines())}
 font=lambda sz:ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",sz)
 title,small=font(26),font(20)
 scenes=[
 ('5_serial_0',False,'串行抓取 · 蓝盒','左手先提起，等待右手期间滑落'),
 ('5_both_0',False,'同步抓取 · 蓝盒','两侧同时闭合并抬升'),
 ('103_zone_0',False,'共享工作区 · 互斥调度','左手退出中央区域后，右手才可进入'),
 ('103_dependent_0',True,'依赖协作 · 双把手工件','左手先握，右手获准闭合后共同抬升'),
 ('103_miss_0',True,'交接故障注入 · 右手未闭合','验证失败，禁止左手释放'),
 ('103_exchange_0',True,'辅助交接 · 双把手工件','右手预接触，确认握稳后左手释放并撤离'),
 ('103_together_0',True,'同步抬升 · 双把手工件','同一刚体，两端同步抬升'),
 ('103_drawer_0','drawer','抽屉收纳 · 滑轨仿真','左手握把手，右手先提起绿罐')]
 proc=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','960x650','-framerate','25','-i','-','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'dual.mp4')],stdin=subprocess.PIPE)
 for idx,(key,kind,label,caption) in enumerate(scenes):
    print(key,flush=True)
    w=Dual(out,records[key]['target'],kind);w.reset()
    for g,body in enumerate(w.geoms):
        if body=="table":w.m.geom_rgba[g]=[.35,.40,.44,1]
        if body in ['object','left_item'] and not (w.drawer and body=="left_item"):
            w.m.geom_rgba[g]=[.06,.39,.86,1] if w.i==5 else ([.98,.43,.12,1] if kind is True else [.03,.68,.28,1])
    w.m.vis.global_.offwidth=960;w.m.vis.global_.offheight=540
    frames=np.load(root/(key+'.npz'))['q']
    with mj.Renderer(w.m,height=540,width=960) as rr:
        cam=mj.MjvCamera();mj.mjv_defaultCamera(cam)
        cam.lookat[:]=[.40,0,-.10];cam.distance=1.08;cam.azimuth=180;cam.elevation=-39 if w.drawer else -28
        for n,q in enumerate(frames):
            w.d.qpos[:]=q;mj.mj_forward(w.m,w.d)
            rr.update_scene(w.d,camera=cam)
            im=Image.new('RGB',(960,650),'#102337')
            im.paste(Image.fromarray(rr.render()),(0,54))
            dr=ImageDraw.Draw(im)
            dr.text((20,8),f"{idx+1:02}   {label}",font=title,fill="white")
            dr.text((745,12),f"MuJoCo   {(n+1)*.04:5.2f} s",font=small,fill="#add4f7")
            if w.drawer:
                t=(n+1)*40
                if t>=8200:caption="右手撤回，左手关闭抽屉"
                elif t>=4330:caption="开度通过，右手搬运、释放与验证"
                elif t>=2980:caption="左手拉开滑轨"
                caption2=caption+f"    开度 {w.d.joint('slide').qpos[0]*1000:.0f} mm"
            else:caption2=caption
            dr.text((20,605),caption2,font=small,fill='#cfe1ee')
            dr.line((0,648,int((n+1)/len(frames)*960),648),fill='#40d3b0',width=4)
            if n==len(frames)-1:
                ok=records[key]['ok']
                dr.text((780,605),'通过' if ok else ('已拦截' if 'miss' in key else '持有失败'),font=small,fill='#40d3b0' if ok else '#ffb773')
                if w.drawer:im.save(out/'drawer.png')
            proc.stdin.write(im.tobytes()*(19 if n==len(frames)-1 else 1))
 proc.stdin.close()
 assert proc.wait()==0

if __name__=='__main__':main(Path(sys.argv[1]))

