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
  for stage,ms,dz,v in [('下降',400,102+max(0,width[c]-31.3)*.8-155-width[c]/2,None),('闭指',500,0,vec(keys[r['grasp']['grip']])),('保持',100,0,None),('抬升',500,100,None)]:
   a.move(ms,[0,0,dz],v)
   if a.desk or a.pen>=4:
    a.guard=False
    return dict(c=c,item=items[c],stage=stage,t=a.stop,before=state(a),desk=a.desk,pre=pre,now=obs('alert'),tests={k:test(a,k) for k in ['hold','up','openup']})
  return dict(c=c,item=items[c],stage='无触发')
 finally:cam.close()
with (root/'probe.jsonl').open('w') as f:
 for line in (root/'sparse.jsonl').read_text().splitlines():
  r=run(json.loads(line));print(r,flush=True);print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
