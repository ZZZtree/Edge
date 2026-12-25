from CrowdDesk import *
from PIL import Image, ImageDraw, ImageFont
import subprocess
out=Path('results/crowd')
def font(n,bold=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',n)
title,body,small=font(26,True),font(21),font(17)
p=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x680','-r','24','-i','-','-an','-vcodec','libx264','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'六物体仿真.mp4')],stdin=subprocess.PIPE)
for j,n in enumerate([3,4,1,10,14]):
 obj,bins,i,a=sample(n)
 b=ReplayWorld(obj,bins,i)
 b.m.geom_rgba[b.m.geom_bodyid==b.m.body('table').id]=[.62,.52,.4,1]
 rr=mj.Renderer(b.m,height=536,width=960)
 z=np.load(out/f'run{n}.npz')
 for l,(q,st) in enumerate(zip(z['q'],z['stages'])):
  b.d.qpos[:]=q;mj.mj_forward(b.m,b.d)
  im=Image.new('RGB',(960,680),'#0b1624')
  im.paste(Image.fromarray(b.picture(rr,False)),(0,76))
  d=ImageDraw.Draw(im)
  d.text((24,19),f'0{j+1}    {CAT[i][0]}  /  {a}',font=title,fill='#f3f7fe')
  d.text((929,36),f'Orin  ·  成功样本回放     种子 {n:02}',font=small,fill='#9cb6cf',anchor='rm')
  delta=(b.d.xpos[b.obj]-z['initial'][-7:-4])*1000
  d.text((24,631),dict(STAGES,end='通过验收',settle='放置检查').get(st,st),font=body,fill='#71dfc5')
  d.text((934,643),'物体位移    X %+d     Y %+d     Z %+d mm'%tuple(np.round(delta)),font=body,fill='white',anchor='rm')
  d.rectangle((0,675,960*(l+1)/len(z['q']),679),fill='#71dfc5')
  if l==38:im.save(out/f'view{n}.jpg')
  p.stdin.write(im.tobytes()*(15 if l==len(z['q'])-1 else 1))
 rr.close();b.close()
p.stdin.close();assert p.wait()==0
