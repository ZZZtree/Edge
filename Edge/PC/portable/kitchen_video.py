from brain_execute import *
from PIL import Image, ImageDraw, ImageFont
import subprocess as sp
D=Path.home()/'Downloads'/'Brain3-Kitchen'
D.mkdir(exist_ok=True)
cases=[(1,6,'口红','lipstick'),(3,6,'胶棒','glue'),(13,6,'细颈瓶','bottle'),(16,6,'粗圆柱','cylinder'),(4,6,'饮料罐','can'),(5,6,'牛奶盒','milk'),(1,9,'口红 · 横放','horizontal')]
def decor(s):
 def shape(x,y,z,a,b,c,color,typ=6):
  g=s.geoms[s.ngeom];s.ngeom+=1
  mj.mjv_initGeom(g,typ,np.array([a,b,c],float),np.array([x,y,z],float),np.eye(3).flatten(),np.array([*color,1],np.float32))
 def cyl(x,y,h,r,col,base=-.235):
  shape(x,y,base+h/2,r,h/2,0,col,5)
 grey=(.42,.51,.55);tile=(.76,.83,.81);oak=(.58,.36,.18);green=(.08,.33,.31);milk=(.9,.88,.8)
 shape(.55,.66,.05,3,.02,.54,grey)
 for j in range(25):
  for k in range(12):
   shape(-2.3+j*.2+k%2*.1,.634,-.225+.082*k,.099,.007,.04,tile)
 shape(.6,.3,-.213,.37,.14,.022,oak)
 for j in range(4):
  x=.26+j*.23
  shape(x,.54,.32,.113,.11,.16,green)
  shape(x,.416,.194,.052,.008,.004,oak)
 for j in range(3):
  x=.47+.10*j
  cyl(x,.245,.15-.026*j,.043,milk,-.191)
  cyl(x,.245,.014,.045,oak,-.041-.026*j)
  cyl(x,.245,.023,.012,oak,-.037-.026*j)
 shape(.6,.3,-.44,.37,.14,.205,green)
 for k in range(4):
  cyl(.82,-.165,.012,.087,milk,-.235+.013*k)
  cyl(.82,-.165,.003,.088,green,-.225+.013*k)
 cyl(.90,-.255,.107,.046,green)
 cyl(.90,-.255,.001,.041,(.14,.085,.045),-.128)
 shape(.90,-.255,-.182,.063,.008,.025,green)
 for j in range(0):
  shape(.89,.26,-.106,.012,.032,.085,(.18,.35,.19),2)
def view(b,d,rr):
 c=mj.MjvCamera();mj.mjv_defaultCamera(c)
 c.lookat[:]=[.533,-.416,-.108];c.distance=.55;c.azimuth=236;c.elevation=-11
 rr.update_scene(d,camera=c)
 s=rr.scene
 for g in s.geoms[:s.ngeom]:
  if g.objid==3 and g.objtype==mj.mjtObj.mjOBJ_GEOM:g.rgba[:]=[.6,.49,.37,1]
 idx=s.ngeom
 decor(s)
 for g in s.geoms[idx:s.ngeom]:
  g.pos[1]=-.84-g.pos[1]
  g.pos[0]-=.11
 return rr.render()
def setup(i,n):
 b=RGBBench(i);b.seed=100*n+i;b.reset(dict(pose=pose(i,n)))
 b.m.vis.global_.offwidth=960;b.m.vis.global_.offheight=540
 return b,mj.Renderer(b.m,height=540,width=960)
if __name__=='__main__' and 'check' in sys.argv:
 b,rr=setup(1,6);Image.fromarray(view(b,b.d,rr)).save('results/look.jpg');rr.close();b.close()




from functools import lru_cache
@lru_cache(None)
def font(sz):
 return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',sz)
def frame(pic,title,stage,t,delta,status,color):
 im=Image.fromarray(pic);g=ImageDraw.Draw(im)
 def tx(x,y,s,size,fill='white',anchor='lm'):g.text((x,y),s,font=font(size),fill=fill,anchor=anchor)
 g.rectangle((0,0,960,55),'#112936')
 tx(22,27,title,23)
 tx(938,27,status,21,color,'rm')
 g.rectangle((0,474,960,540),'#112936')
 tx(22,506,stage,23,'#8BE3D3')
 tx(204,506,f'{t/1000:.2f} s',20)
 tx(407,506,f'抬升   {delta[2]:+.0f} mm',20)
 tx(702,506,f'横移 X   {delta[0]:+.0f} mm',20)
 g.rectangle((0,534,int(959*t/3630),539),'#49D8BB')
 return im.tobytes()
def clip(i,n,k,name,number,stem,ref):
 b,rr=setup(i,n)
 class Movie(Program):
  def step(self,d,q):
   super().step(d,q)
   if (len(self.timings)+1)%40==0:record(self)
 def record(p):
  seq.append((view(b,p.d,rr),getattr(p,'stage','start'),round((p.d.time-b.d.time)*1000),(p.d.xpos[b.obj]-b.origin)*1000))
 try:
  seq=[];p=Movie(b,b.observe(b.d),'PD'+k+'LXH')
  record(p);r=p.test();record(p)
  assert np.allclose(ref['delta'],r['delta'],atol=.001) and r['reason']==ref['reason'] and r['audit_ok']==ref['audit_ok'],(r,ref)
  title=f'{number}    {name}   /   '+('侧握' if k=='A' else '两指捏')+'   ·   '+(' × '.join(map(str,sizes[i])))+' mm'
  passed=r['audit_ok'] and r['accept']
  label='搬运成功' if passed else {'visual_drift':'预演未通过 · 位移不符','tracking error':'预演中断 · 关节跟踪偏差','lost_visual':'预演未通过 · 目标离开视野'}[r['reason']]
  path=D/(stem+'.mp4')
  proc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x540','-r','25','-i','-','-an','-c:v','libx264','-threads','4','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(path)],stdin=sp.PIPE)
  names=dict(start='起始位置',approach='接近',descend='下降',close='闭合',lift='抬升',carry='水平搬运',hold='保持')
  for j,(pic,stage,t,delta) in enumerate(seq):
   last=j==len(seq)-1
   data=frame(pic,title,names[stage],t,delta,label if last else ('执行回放' if passed else '预演回放'),'#7ce4c9' if passed else '#ffbf77')
   for _ in range(36 if last else 16 if not j else 1):proc.stdin.write(data)
  proc.stdin.close();assert proc.wait()==0
  print(path.name,r['reason'],np.round(r['delta'],1),flush=True)
 finally:rr.close();b.close()
if __name__=='__main__' and 'check' not in sys.argv:
 for j,(i,n,name,stem) in enumerate(cases,1):
  record=next(x for x in read('execution') if x['key']==[i,n])
  ref=record.get('result') or record['attempts'][0]
  clip(i,n,ref['code'][2],name,f'{j:02d}',stem,ref)
 base=next(x for x in read('filtered') if x['i']==1 and x['n']==6)['options']['A']
 clip(1,6,'A','口红 · 无记忆','00','baseline',base)


