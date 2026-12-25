from brain_guard import *
from kitchen_video import frame,view,D,sp
from brain_stack import read
def make(x=0,guard=True,drop=False,miss=False):
 b=Extended(1);b.seed=901 if miss else 601
 b.reset(dict(pose=pose(1,9) if miss else pose(1,6) if drop else [6,True,8,x,0]))
 b.m.vis.global_.offwidth=960;b.m.vis.global_.offheight=540
 rr=mj.Renderer(b.m,height=540,width=960)
 seq=[]
 def film(p):
  seq.append((view(b,p.d,rr),getattr(p,'stage','approach'),round((p.d.time-b.d.time)*1000),(p.d.xpos[b.obj]-b.origin)*1000))
 p=probe(guard,drop,film)(b,b.observe(b.d),'PDALXH' if miss else 'PDBLXH')
 r=p.test();film(p);rr.close();b.close()
 print(x,r['reason'],len(seq),flush=True)
 nm='松手测试' if drop else '横放抓空' if miss else '直立口红'
 title=nm+'  /  '+(('视觉中止' if guard else '旧版') if drop or miss else f'起点 X 偏移 {x:+d} mm')
 names=dict(approach='接近',descend='下降',close='闭合',lift='抬升',carry='横移',hold='保持')
 out=[]
 for j,(pic,s,t,d) in enumerate(seq):
  last=j==len(seq)-1
  label='模拟松手' if drop and t>=2930 else '预演'
  if last:label=('中止后续指令' if guard else '走完整段后判失败') if not r['accept'] else '搬运成功'
  data=frame(pic,title,names[s],t,d,label,'#ffcb7e' if not r['accept'] else '#7ce4c9')
  out.append(cv2.resize(np.frombuffer(data,np.uint8).reshape(540,960,3),(640,360),interpolation=cv2.INTER_AREA))
 return out
def render(name,panels):
 w=640*len(panels)
 proc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x360','-r','15','-i','-','-an','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(D/(name+'.mp4'))],stdin=sp.PIPE)
 for i in range(-10,max(map(len,panels))+30):proc.stdin.write(np.hstack([a[min(len(a)-1,max(0,i))] for a in panels]).tobytes())
 proc.stdin.close();assert proc.wait()==0
render('positions',[make(x) for x in [-100,0,100]])
render('miss',[make(guard=g,miss=True) for g in (False,True)])
render('drop',[make(guard=g,drop=True) for g in (False,True)])
