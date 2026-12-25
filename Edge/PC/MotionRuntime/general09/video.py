from pathlib import Path
import json,subprocess,io,bisect,math
from PIL import Image,ImageFont,ImageDraw
d=Path('results');out=Path.home()/'Downloads'
def rows(k):return [json.loads(l) for l in (d/(k+'.jsonl')).read_text(encoding='utf8').splitlines()]
data={r['idx']:r for r in rows('general')};films={v['idx']:v for v in rows('films')}
font=lambda n,heavy=False:ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if heavy else '')+'.ttc',n)
h=font(24,True);small=font(16);medium=font(18,True);tiny=font(14)
fg='#e9f2fc';muted='#a5bbd0';green='#68dfc5';amber='#ffbb76'
def ok(v):return bool(v and v['status']=='成功')
seq=[]
for c in [8,2,6,7,9,10,11,12,13,14,15,0,1,3,4,5]:
 ids=[i for i in films if data[i]['c']==c]
 seq.append(max(ids,key=lambda i:(int(ok(data[i]['live']))-int(ok(data[i]['base'])),ok(data[i]['live']),data[i]['i']==2,data[i]['g']==0)))
print(seq,flush=True)
def canvas(idx,t,n):
 r=data[idx];f=films[idx];fr=f['frames']
 row=fr[max(0,bisect.bisect_right([v[0] for v in fr],t)-1)]
 im=Image.new('RGB',(960,540),'#101923');p=ImageDraw.Draw(im)
 im.paste(Image.open(d/row[3]),(0,95));p.line((480,95,480,455),fill='#101923',width=3)
 p.text((22,11),r['item'],font=h,fill=fg)
 p.text((173,17),f"{r['grip']}   /   偏航 {r['yaw']}°   /   高度 {r['dz']:+} mm",font=small,fill=muted)
 p.text((936,15),f"MOTIONRUNTIME    09      ·      {n:02d} / 16",font=small,fill=green,anchor='ra')
 p.line((22,53,937,53),fill='#344453')
 for j,v in enumerate([r['base'],r['live']]):
  x=22+480*j;status=v['status'] if v else '未执行'
  p.text((x,62),['直接抓取','预演后执行'][j],font=medium,fill=[fg,green][j])
  done=t>=f['stops'][j]
  s=status if done else ('下降' if t<f['end'] else '执行中')
  p.text((x+435,64),s,font=small,anchor='ra',fill=green if s=='成功' else amber if done else muted)
  p.text((x,465),f'物体高度变化   {row[j+1]:+.1f} mm',font=small,fill=fg)
  p.text((x+435,465),'已停止' if done else f'{t} ms',font=small,fill=muted,anchor='ra')
 note=('下降阶段触发保护' if r['approach'] else '三次预演均未通过，右侧保持张手') if v is None else ('预演选择　'+['保持原位','X 方向 +5 mm','X 方向 −5 mm'][r['selected']])
 p.text((22,505),note,font=tiny,fill=green)
 p.text((936,505),'慢放  ·  主测代表样例  ·  不含推理或预演等待',font=tiny,fill=muted,anchor='ra')
 p.line((0,538,int(960*min(t/fr[-1][0],1)),538),fill=green,width=4)
 return im
proc=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x540','-r','15','-i','-','-c:v','libx264','-threads','3','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'MotionRuntime-09.mp4')],stdin=subprocess.PIPE)
for n,idx in enumerate(seq,1):
 f=films[idx]
 for t in range(0,f['frames'][-1][0],40):
  proc.stdin.write(canvas(idx,t,n).tobytes())
 last=canvas(idx,f['frames'][-1][0],n)
 last.save(out/f'MotionRuntime-09-{n:02d}.png') if n<=3 else None
 for _ in range(17):proc.stdin.write(last.tobytes())
proc.stdin.close();assert not proc.wait()
