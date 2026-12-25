from pathlib import Path
import json,subprocess,io,bisect,math
from PIL import Image,ImageFont,ImageDraw
d=Path('results');out=Path.home()/'Downloads'
def rows(k):return [json.loads(l) for l in (d/(k+'.jsonl')).read_text(encoding='utf8').splitlines()]
data={r['idx']:r for r in rows('runs')};films={v['idx']:v for v in rows('film') if not v['extra']}
font=lambda n,heavy=False:ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if heavy else '')+'.ttc',n)
h=font(24,True);small=font(16);medium=font(18,True);tiny=font(14)
fg='#e9f2fc';muted='#a5bbd0';green='#68dfc5';amber='#ffbb76'
def ok(v):return bool(v and v['status']=='成功')
seq=[24,6,18,78,39,27,9]+[6*i for i in [0,2,5,7,8,9,10,11,12,14,15,16,17,18,19,20,21]]
def canvas(idx,t,n):
 r=data[idx];f=films[idx];fr=f['frames']
 row=fr[max(0,bisect.bisect_right([v[0] for v in fr],t)-1)]
 im=Image.new('RGB',(960,540),'#101923');p=ImageDraw.Draw(im)
 im.paste(Image.open(d/row[3]),(0,95));p.line((480,95,480,455),fill='#101923',width=3)
 p.text((22,11),r['name'],font=h,fill=fg)
 pos='直立' if r['pose'][1] else ('横放' if r['c'] in [0,1,3,4,5,6,13,14,15] else '常规')
 p.text((197,17),f"{pos}   /   宽 {r['width']} mm   /   千问首选 "+['两指捏','侧握'][r['modes'][0]],font=small,fill=muted)
 p.text((936,15),f"MOTIONRUNTIME    13      ·      {n:02d} / {len(seq)}",font=small,fill=green,anchor='ra')
 p.line((22,53,937,53),fill='#344453')
 for j,v in enumerate(r['rr']):
  x=22+480*j;status=v['direct']['status'];selected=(j==r['modes'][0])
  p.text((x,62),['两指捏','侧握'][j]+('   ·   千问首选' if selected else ''),font=medium,fill=green if selected else fg)
  done=t>=f['stop'][j]
  s=status if done else ('接近' if t<620 else '执行中')
  p.text((x+435,64),s,font=small,anchor='ra',fill=green if s=='成功' else amber if done else muted)
  p.text((x,465),f'物体高度变化   {row[j+1]:+.1f} mm',font=small,fill=fg)
  p.text((x+435,465),'已停止' if done else f'{t} ms',font=small,fill=muted,anchor='ra')
 p.text((22,505),'同一物体起点   /   两种手势直接执行   /   慢放',font=tiny,fill=green)
 p.text((936,505),'桌面保护触发后冻结相应画面',font=tiny,fill=muted,anchor='ra')
 p.line((0,538,int(960*min(t/fr[-1][0],1)),538),fill=green,width=4)
 return im
proc=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x540','-r','15','-i','-','-c:v','libx264','-threads','3','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'MotionRuntime-13.mp4')],stdin=subprocess.PIPE)
for n,idx in enumerate(seq,1):
 f=films[idx]
 for t in range(0,f['frames'][-1][0],40):
  proc.stdin.write(canvas(idx,t,n).tobytes())
 last=canvas(idx,f['frames'][-1][0],n)
 last.save(out/f'MotionRuntime-13-{n:02d}.png') if n<=3 else None
 for _ in range(12):proc.stdin.write(last.tobytes())
proc.stdin.close();assert not proc.wait()
