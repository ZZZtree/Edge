from brain9.movie9 import *
from PIL import ImageDraw,ImageFont
import csv
@functools.lru_cache(None)
def font(sz,bold):
 return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',sz)
navy='#091923';panel='#102936';white='#F0F6FA';grey='#B5CAD4';mint='#68E5C0';orange='#FFB471';blue='#8ECAFF'
def txt(g,x,y,s,size=22,c=white,anc='lm',b=False):
 g.text((x,y),s,font=font(size,b),anchor=anc,fill=c)
def video(n,w,h):
 return subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','25','-i','-','-an','-c:v','libx264','-threads','6','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(d/n)],stdin=subprocess.PIPE)
def write(p,img,n=1):
 buf=img.tobytes()
 for _ in range(n):p.stdin.write(buf)
def end(p):
 p.stdin.close();assert p.wait()==0
names={'approach':'接近','descend':'下降','close':'闭合','lift':'试提','carry':'右移','hold':'保持'}
errors={'invalid':'漏掉右移，已拦截','dropped':'搬运中滑落','not_lifted':'未能抬起','probe_failed':'试提失败','lift_unverified':'抬升未通过验证','ok':'物理审计未通过'}
def obj(r):return (f"长方体   {r['w']} × {r['w']} × {r['l']} mm" if r['i']==5 else f"圆柱   Ø{r['w']} × {r['l']} mm")
class Clip:
 def __init__(self,k,m='plan'):
  self.r=r=get(k);self.k=k;self.m=m
  self.z,self.kind,self.n=choose(r,m)
  self.frames=self.z['frames']
  self.path=d/f'{k}_{m if m=="plan" or r["plan"]["hand"]!=r["intent"]["hand"] else "plan"}'
  self.run=r['runs'].get(r[m]['hand'],{})
  self.ok=self.run.get('ok',False)
  self.label='验收通过' if self.ok else errors[self.z['reason']]
  self.color=mint if self.ok else orange
  self.stage=self.kind+(f"   ·   候选 {self.n}" if self.n else '')
 def at(self,j):
  j=min(len(self.frames)-1,max(0,j))
  ms,stage,q=self.frames[j]
  dx,dy,dz=(np.array(q[-7:-4])-self.frames[0][-1][-7:-4])*1000
  pic=Image.open(self.path/f'{j:03}.jpg')
  return pic,names.get(stage,'起始'),dx,dz,ms
def overview():
 p=video('Generalization-Overview.mp4',1600,1080)
 for chapter in range(4):
  cs=[Clip(i) for i in range(chapter*4,chapter*4+4)]
  for j in range(-10,123):
   im=Image.new('RGB',(1600,1080),navy);g=ImageDraw.Draw(im)
   txt(g,24,34,f'0{chapter+1} / 04',24,mint,b=True)
   txt(g,161,34,obj(cs[0].r),30,b=True)
   txt(g,1576,34,'千问直接编排    /    上提 100 mm  +  右移 100 mm  +  保持',23,grey,'rm')
   for q,c in enumerate(cs):
    x=20+q%2*786;y=67+q//2*493
    pic,stage,dx,dz,ms=c.at(j)
    im.paste(pic.resize((774,435),Image.Resampling.LANCZOS),(x,y))
    g.rounded_rectangle([x+13,y+12,x+193,y+54],8,fill=navy)
    txt(g,x+24,y+32,f"{c.k+1:02}   /   {c.r['angle']:+d}°",24,white,b=True)
    txt(g,x+179,y+32,'捏' if c.r['plan']['hand']=='B' else ('握' if c.r['plan']['hand']=='A' else '—'),22,mint,'rm',True)
    g.rectangle((x,y+435,x+773,y+481),fill=panel)
    done=j>=len(c.frames)-1 or c.n==0
    txt(g,x+13,y+457,c.kind,21,grey)
    txt(g,x+132,y+457,c.label if done else stage,22,c.color if done else white,b=True)
    txt(g,x+758,y+457,f'上提 {dz:+.0f}     右移 {dx:+.0f} mm',21,grey,'rm')
   txt(g,20,1061,'JETSON ORIN   /   MuJoCo  物理轨迹回放       失败场景显示运动时间最长的预演，停止后保留末帧',19,grey)
   txt(g,1576,1061,f'本组通过  {sum(c.ok for c in cs)} / 4',21,mint,'rm',True)
   if j==60:im.save(d/f'grid{chapter}.jpg',quality=92)
   write(p,im)
 end(p)
def wide(c,j):
 r=c.r;pic,stage,dx,dz,ms=c.at(j)
 im=Image.new('RGB',(1320,760),navy);g=ImageDraw.Draw(im)
 txt(g,26,43,f"{c.k+1:02} / 16",25,mint,b=True)
 txt(g,166,43,obj(r)+f"     {r['angle']:+d}°",30,b=True)
 txt(g,1290,43,'Qwen3.5-9B   /   SFT v1   +   RSI',21,grey,'rm')
 im.paste(pic,(20,86))
 g.rectangle([994,86,1300,625],fill=panel)
 txt(g,1015,116,'千问动作输出',19,grey)
 txt(g,1015,157,r['plan']['raw'],29,white,b=True)
 txt(g,1015,214,c.stage,21,blue)
 done=j>=len(c.frames)-1 or c.n==0
 txt(g,1015,259,c.label if done else stage,27,c.color if done else white,b=True)
 g.line((1015,300,1278,300),fill='#345563')
 for i,(key,v) in enumerate([('物体上提',dz),('物体右移',dx)]):
  y=343+69*i
  txt(g,1015,y,key,20,grey)
  txt(g,1279,y,f'{v:+.1f} mm',24,white,'rm',True)
 txt(g,1015,475,'目标位移',19,grey);txt(g,1279,475,'各 100 mm',21,white,'rm')
 g.line((1015,515,1278,515),fill='#345563')
 txt(g,1015,548,'混合方案对照',18,grey)
 other=Clip(c.k,'intent')
 txt(g,1015,589,('几何选捏' if r['intent']['hand']=='B' else '几何选握')+'  ·  '+other.label,20,other.color,b=True)
 txt(g,23,673,r['cmd'],26,b=True)
 txt(g,23,726,'Orin 端仿真   /   显示正式执行或最长失败预演   /   非实机',19,grey)
 txt(g,1292,725,f'场景偏移  ({r["pos"][3]:+d}, {r["pos"][4]:+d}) mm       仿真 {ms/1000:.2f} s',19,grey,'rm')
 return im
def detail():
 p=video('Generalization-Full.mp4',1320,760)
 for k in range(16):
  c=Clip(k)
  for j in range(len(c.frames)):
   im=wide(c,j)
   if k==2 and j==68:im.save(d/'preview.jpg',quality=95)
   write(p,im,1+(12 if j==0 else 0)+(32 if j==len(c.frames)-1 else 0))
 end(p)
if __name__=='__main__':
 if sys.argv[1]=='overview':overview()
 else:detail()
