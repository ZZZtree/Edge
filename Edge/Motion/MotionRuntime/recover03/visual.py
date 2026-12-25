import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'asks.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6],saved=h.trace[5])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result
from scene03 import *
import copy
def state(a):
 m,d=a.m,a.d
 ps=[(-ct.dist*1000,'/'.join(m.body(m.geom_bodyid[g]).name for g in ct.geom)) for ct in d.contact if ct.efc_address>=0]
 p,pair=max(ps+[(0,'')])
 return dict(mm=round(float(p),3),pair=pair,z=a.trace[-1][0],touch=a.trace[-1][1])
def clone(a):
 b=copy.copy(a);b.d=copy.copy(a.d);b.trace=[];b.pen=b.desk=0
 return b
def test(a,name):
 b=clone(a)
 if name=='openup':b.move(150,cmd=np.zeros(20))
 b.move(200,[0,0,0 if name=='hold' else 10]);b.move(100)
 return dict(**state(b),peak=round(float(b.pen),3),desk=b.desk,shift=round(float(np.linalg.norm(b.d.xpos[b.b]-a.d.xpos[a.b])*1000),2))
def run(r):
 c=r['c'];m=build(c);cam=Camera(m)
 try:
  a=spawn(m,c,starts[c])
  for p in r['path']:
   if 'move' in p:a.move(210,p['move']);a.move(60)
  def obs(tag):
   try:return cam.read(a,str(c)+tag)[1][:2]
   except RuntimeError:return None
  pre=obs('pre')
  keys={'拇食二指':[30,50,0,0,0,45],'拇食中三指':[30,50,50,0,0,45],'五指':[30,40,40,40,40,45]}
  a.guard=True
  seq=[]
  def check():
   now=obs('t'+str(a.stop))
   if not now or not pre:return True
   delta=(np.array(now)-pre).round(2)
   msg='灵巧手正在桌面闭指抓取，尚未抬升。根据两个侧视相机的物品可见框中心相对初始位移判断。向上为正，单位毫米，约1.5毫米像素分辨率。判断是否有下压或推偏物体的风险，选择下一动作。上移表示停止闭指并抬腕卸压。'
   u=f'正视横向{delta[0,0]}，竖向{delta[0,1]}。侧视横向{delta[1,0]}，竖向{delta[1,1]}。'
   ans=ask(8,c*30+a.stop//25,msg,u,'root ::= "继续" | "上移" | "暂停" | "松开"',None)
   seq.append(dict(t=a.stop,delta=delta.tolist(),ans=ans,truth=state(a)))
   return ans!='继续'
  a.check=check
  for stage,ms,dz,v in [('下降',400,102+max(0,width[c]-31.3)*.8-155-width[c]/2,None),('闭指',500,0,vec(keys[r['grasp']['grip']])),('保持',100,0,None),('抬升',500,100,None)]:
   a.active=stage=="闭指"
   a.move(ms,[0,0,dz],v)
   if a.desk or a.pen>=4 or a.halt:
    a.active=False
    a.guard=False
    return dict(seq=seq,visual=a.halt,c=c,item=items[c],stage=stage,t=a.stop,before=state(a),desk=a.desk,pre=pre,now=obs('alert'),tests={k:test(a,k) for k in ['hold','up','openup']})
  return dict(seq=seq,c=c,item=items[c],stage='无触发')
 finally:cam.close()
try:
 with (root/'visual.jsonl').open('w') as dest:
  for line in (root/'sparse.jsonl').read_text().splitlines():
   result=run(json.loads(line));print(json.dumps(result,ensure_ascii=False),file=dest,flush=True)
finally:f.close();s.close();x.close()
