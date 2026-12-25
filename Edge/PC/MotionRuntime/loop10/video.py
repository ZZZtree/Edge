from pathlib import Path
import json,subprocess,math
from PIL import Image,ImageFont,ImageDraw
d=Path('results');out=Path.home()/'Downloads'
def read(k):return [json.loads(l) for l in (d/(k+'.jsonl')).read_text(encoding='utf8').splitlines()]
clips=read('films')+read('follow')
font=lambda n,heavy=False:ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if heavy else '')+'.ttc',n)
h=font(23,True);small=font(16);medium=font(19,True)
fg='#e9f2fc';muted='#a5bbd0';green='#68dfc5';amber='#ffbb76'
def canvas(c,fr,num,end):
 r=c['v'];live=c['live'];retry=c.get('retry',False)
 im=Image.new('RGB',(960,540),'#101923');p=ImageDraw.Draw(im)
 im.paste(Image.open(d/fr[-1]),(0,95));p.line((480,95,480,455),fill='#101923',width=3)
 p.text((22,10),c['item']+'   /   '+r['plan'],font=h,fill=fg)
 p.text((936,14),f"MOTIONRUNTIME    10      ·      #{c['idx']}",font=small,fill=green,anchor='ra')
 p.line((22,50,937,50),fill='#344453')
 phase=('重新开局 · ' if retry else '')+('正式执行' if live else ('完整预演' if retry else '抓取前预演'))+'   /   第 '+str(c['n'])+' 轮'
 p.text((22,60),phase,font=medium,fill=green if live else amber)
 p.text((936,62),'左侧斜视   /   右侧俯视',font=small,fill=muted,anchor='ra')
 s='物体升高 '+str(round(fr[1],1))+' mm'
 p.text((22,465),s,font=medium,fill=fg)
 p.text((938,466),str(fr[0])+' ms',font=small,fill=muted,anchor='ra')
 if live:note='完整预演通过，千问确认执行' if retry else '预演通过，千问确认执行'
 elif retry:note='千问选择'+r['judge']+'，完整预演未通过，运行时拦截'
 elif r['blocked']:note='千问要求执行，运行时拦截并返回失败原因'
 elif r['approved']:note='千问选择执行'
 else:note='预演未通过'
 if end:
  p.text((22,503),note,font=small,fill=muted)
  p.text((938,501),c['result'],font=medium,fill=green if c['result'] in ['可执行','成功'] else amber,anchor='ra')
 else:p.text((22,503),'各轮从同一起点重放，时间不含模型等待。',font=small,fill=muted)
 return im
proc=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x540','-r','15','-i','-','-c:v','libx264','-threads','3','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'MotionRuntime-10.mp4')],stdin=subprocess.PIPE)
for id in [200,56,98,146,152,242]:
 for c in clips:
  if c['idx']!=id:continue
  print(id,c['n'],c['v']['plan'],c['result'])
  for f in c['frames']:
   im=canvas(c,f,id,f==c['frames'][-1]);proc.stdin.write(im.tobytes())
  if c['live'] and id==200:im.save(out/'MotionRuntime-10.png')
  for _ in range(18):proc.stdin.write(im.tobytes())
proc.stdin.close();assert not proc.wait()
