from PIL import Image,ImageDraw,ImageFont
import json,csv,zipfile,io,bisect,subprocess,functools
import numpy as np
from pathlib import Path
ink='#f3f6fb'; dim='#b1c2d1';bg='#0c1725'; muted='#2b3d50'
colors=['#ffc270','#4ee0c2']
@functools.lru_cache(None)
def font(size,b):
 return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',size)
def txt(x,y,msg,size=22,c=ink,b=False,anchor='lm'):
 d.text((x,y),str(msg),font=font(size,b),fill=c,anchor=anchor)
def rows(f,k):
 return [a for a in csv.DictReader(open(f+'.csv',encoding='utf8')) if a['trial'].endswith(k)]
def extract(k):
 doc=json.loads(Path('66-'+k+'.json').read_text(encoding='utf8'))
 steps=doc['steps']; start=steps[0]['start']
 end=steps[-1]['start']+steps[-1]['seconds']-start
 lang=rows('language',k);frames=rows('frames',k)
 assert len(frames)==1200 and len(lang)==12 and doc['ok'] and doc['events'][0]['redirect']
 stamps=[float(x['captured'])-start for x in frames]
 requests=[tuple(float(a[q])-start for q in ('sent','first','end')) for a in lang]
 assert stamps==sorted(stamps)
 out=dict(elapsed=end,first=np.mean([b-a for a,b,c in requests])*1000,finish=np.mean([c-a for a,b,c in requests])*1000,vision=np.percentile([(float(f['end'])-float(f['due']))*1000 for f in frames],99),choices=''.join(x['choice'] for x in lang),opening=steps[0]['opening'],redirect=steps[1]['start']-start+3.495)
 print(k,out,flush=True)
 return stamps,requests,out
m=[extract(k) for k in 'XG']
assert m[0][2]['choices']==m[1][2]['choices']
z=zipfile.ZipFile('views.zip')
same='G0.jpg' not in z.namelist()
report={'same_positions':same,'X':m[0][2],'G':m[1][2]}
Path('metrics.json').write_text(json.dumps(report,indent=2))
end=max(t[2]['elapsed'] for t in m)
fps=25
@functools.lru_cache(8)
def frame(key):
 return Image.open(io.BytesIO(z.read(key+'.jpg'))).convert('RGB')
proc=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','1600x900','-framerate','25','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart','EdgeHarness_XG.mp4'],stdin=subprocess.PIPE)
for n in range(int(np.ceil((end+4)*fps))):
 t=n/fps
 final=t>=end
 im=Image.new('RGB',(1600,900),bg);d=ImageDraw.Draw(im)
 txt(30,34,'EdgeHarness    /    厨房收纳实测',28,ink,True)
 txt(1570,34,'JETSON AGX ORIN    /    MuJoCo     •     SEED 66     /     1×',18,dim,False,'rm')
 changed=t>=m[0][2]['redirect']
 txt(30,83,('执行中改令    改放茶叶进抽屉，麦片和咖啡分别放入托盘' if changed else '初始指令    拉开抽屉，放入麦片，其余两件食品分别放入托盘'),26,colors[1] if changed else ink,True)
 txt(1570,83,'实测汇总' if final else f'{t:05.2f} s',24,ink,True,'rm')
 for j,(stamps,reqs,stats) in enumerate(m):
  x=800*j;c=colors[j]
  i=max(0,bisect.bisect_right(stamps,t)-1)
  stage=i//300
  d.rectangle((x+1,119,x+798,171),fill='#1a2b3e')
  txt(x+26,144,['X   /   独立线程基线','G   /   EdgeHarness'][j],24,c,True)
  action=['拉开抽屉','茶罐 → 抽屉' if t>=stats['redirect'] else '茶罐 → 托盘 1','麦片 → 托盘 1','咖啡 → 托盘 2'][stage]
  txt(x+774,144,'收纳完成' if t>=stats['elapsed'] else f'0{stage+1}    {action}',22,ink,True,'rm')
  img=frame(('X' if same else 'XG'[j])+str(i))
  im.paste(img.crop((1,34,799,512)),(x+1,172))
  d.rectangle((x+1,650,x+798,656),fill=muted)
  d.rectangle((x+1,650,x+1+int(797*min(1,t/stats['elapsed'])),656),fill=c)
  if final:
   txt(x+28,700,'四段执行完成   ·   耗时 %.2f s   ·   抽屉开度 %.2f mm'%(stats['elapsed'],stats['opening']),22,c,True)
  else:
   count=sum(t>=a for a,b,e in reqs)
   a,b,e=reqs[max(0,count-1)]
   state='等待首个请求' if not count else '等待首个动作输出' if t<b else '已输出动作，仍在生成' if t<e else '该请求已结束'
   txt(x+26,692,'语言请求  %02d / 12'%count,20,dim)
   txt(x+774,692,state,21,c,True,'rm')
   d.rounded_rectangle((x+28,720,x+772,731),5,fill=muted)
   if count:
    w=min(744,int(744*(min(t,e)-a)/2.1))
    v=min(w,int(744*(b-a)/2.1))
    d.rectangle((x+28,720,x+28+v,731),fill=c)
    if w>v:d.rectangle((x+28+v,720,x+28+w,731),fill='#a099d9')
  for h,(label,key) in enumerate([('平均首动作','first'),('平均请求完成','finish'),('视觉 P99','vision')]):
   xx=x+28+h*257
   txt(xx,766,label,18,dim)
   txt(xx,804,'%.1f ms'%stats[key],27,c if h==1 else ink,True)
 d.rectangle((0,840,1599,899),fill='#17283b')
 txt(28,869,'两组轨迹逐帧一致，12 次动作选择相同。' if final and same else '色条显示当前请求耗时，紫色为首动作输出后的续写。',20,ink)
 txt(1570,869,'X 固定输出 32 token     /     G 选定动作即停     ·     指标为全程统计',18,dim,False,'rm')
 if n in (0, int(17*fps),int((end+1)*fps)):im.save('view'+str(n)+'.jpg',quality=95)
 proc.stdin.write(im.tobytes())
proc.stdin.close()
assert proc.wait()==0
