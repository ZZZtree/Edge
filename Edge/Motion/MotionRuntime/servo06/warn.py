import sys,json,statistics
from pathlib import Path
sys.path[:0]=['rc365/ch45','rc365']
import loop
from loop import Backend,Scheduler,Request,ns,C
out=Path(__file__).parent/'results'
x=Backend();x.lib.select44.restype=None;x.lib.select44(1);assert x.lib.workers42(4)==0
s=Scheduler(x,[]);s.change('new','skill')
f=(out/'warnasks.jsonl').open('w')
def ask(level,case,sysmsg,user,grammar,expected):
 loop.prompt=lambda *a:(sysmsg,user,grammar,[])
 t=ns();h=s.submit(Request(s.task,s.rev,s.epoch,case+level*100,t,t+60000000000,user,'root',('state',),skill='skill-'+str(level)))
 assert h.done.wait(65)
 r=dict(level=level,case=case,system=sysmsg,user=user,grammar=grammar,expected=expected,raw=h.result,status=h.status,ms=round((ns()-t)/1e6,2),ttft=round((h.trace[2]-t)/1e6,2),tokens=h.trace[6],saved=h.trace[5])
 print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
 print(level,case,h.status,h.result,r['ms'],r['tokens'],flush=True)
 if not h.result:print(s.events[-2:],flush=True)
 return h.result
from scene06 import *
import copy
def rows(key):return list(map(json.loads,(root/(key+'.jsonl')).read_text().splitlines()))
def opp(h):return 'tf' in h and bool(set(h)&{'if','mf','rf','lf'})
def held(a):
 hist=a.trace[-41:]
 return bool(min(z for z,h in hist)>=90 and max(z for z,h in hist)<=110 and sum(opp(h) for z,h in hist)>=39)
def run(a,cam,idx,ref,live):
 c=a.c;a.failed='';a.cross=0;a.guard=True;a.peak=[0.,0.,0.];a.warned=False
 data=dict(idx=idx,item=items[c],dz=ref['dz'],grip=ref['grip'],live=live,seq=[],lift=False,carry=False)
 start=a.d.time;origin=a.d.xpos[a.b].copy()
 def observe(tag):
  try:return cam.read(a,f'w{idx}_{tag}')[0]
  except RuntimeError:return None
 if live:base=observe('start')
 changes=[]
 def check(n):
  now=observe(n)
  delta='遮挡' if now is None or base is None else str((now-base).round(1).tolist())
  hits=a.trace[-1][1]
  touch='拇指和其他指' if opp(hits) else ('仅拇指' if 'tf' in hits else ('仅其他指' if hits else '无'))
  sysmsg='桌面抓取正在闭指。判断能否继续抓稳并输出下一动作。物品受压下陷接近4毫米将失败，提前上移可卸压。单侧接触并明显水平跑偏时手腕可跟随物品微调。无明显风险时继续。无法恢复时暂停。位移为右、前、上方向毫米，正数为正向。'
  u=f'闭指进度{n//5}%。双侧视图估计物体相对起点位移{delta}。接触：{touch}。物品压桌深度{a.pressure:.2f}毫米。已微调{changes}。'
  flag='单侧下压告警' if a.pressure>=2.4 and not opp(hits) and hits else '未触发单侧下压告警'
  u=flag+'。'+u
  sysmsg='桌面抓取控制。单侧下压告警表示当前抓取很可能失败，需立即解除向下挤压，禁止继续闭合。物体尚未受单侧挤压且无明显跑偏时继续。根据风险选择手腕动作，上移会暂停闭合并卸压。'
  ans=ask(6,idx*20+len(data['seq']),sysmsg,u,'root ::= "继续" | "上移" | "左移" | "右移" | "前移" | "后移" | "暂停"',None)
  rec=dict(n=n,answer=ans,state=u,t=round((a.d.time-start)*1000),applied=False)
  data['seq'].append(rec)
  if ans=='继续':return []
  moves={'上移':[0,0,5],'左移':[-5,0,0],'右移':[5,0,0],'前移':[0,5,0],'后移':[0,-5,0]}
  if ans not in moves or len(changes)>=3:return None
  changes.append(ans);rec['applied']=True
  return moves[ans]
 a.check=check
 a.move(400,[0,0,102+max(0,width[c]-31.3)*.8-155-width[c]/2+ref['dz']])
 if not a.failed:
  a.monitor=live
  a.move(500,cmd=vec([30,40,40,40,40,45] if ref['grip']=='五指' else [30,50,50,0,0,45]))
  a.monitor=False
 if not a.failed:a.move(100)
 if not a.failed and opp(a.trace[-1][1]):
  a.move(500,[0,0,100])
  if not a.failed:a.move(205)
  data['lift']=not a.failed and held(a)
  if data['lift']:
   xy=a.d.xpos[a.b,:2].copy()
   a.move(600,[100,0,0])
   if not a.failed:a.move(205)
   data['carry']=bool(not a.failed and held(a) and min(z for z,h in a.trace[-161:])>=90 and np.linalg.norm((a.d.xpos[a.b,:2]-xy)*1000-[100,0])<=15)
  status='通过' if data['carry'] else ('搬运失败' if data['lift'] else '抬升失败')
 else:status='缺对向接触'
 data.update(status=a.failed or status,ms=round((a.d.time-start)*1000),peak=a.peak,changes=changes,xyz=((a.d.xpos[a.b]-origin)*1000).round(2).tolist())
 return data
try:
 with (root/'warn.jsonl').open('w') as dest:
  idx=0
  for row in rows('axis'):
   c=row['c'];m=build(c);cam=Camera(m)
   try:
    a=spawn(m,c,starts[c])
    for p in row['path']:
     if 'move' in p:a.move(210,p['move']);a.move(60)
    corr=next(q['delta'] for q in rows('trim') if q['c']==c)
    a.move(220,corr);a.move(60)
    for ref in rows('scan'):
     if ref['c']!=c or not ((ref['grip']=='五指' and ref['dz']==0) or (ref['carry']) or (c==4 and ref['grip']=='五指' and ref['dz']==-15)):continue
     for live in (False,True):
      b=copy.copy(a);b.d=copy.copy(a.d);b.trace=[]
      rec=run(b,cam,idx,ref,live)
      print(json.dumps(rec,ensure_ascii=False),file=dest,flush=True)
      print('CASE',idx,c,live,rec['status'],rec['changes'],rec['ms'],flush=True)
     idx+=1
   finally:cam.close()
finally:f.close();s.close();x.close()
