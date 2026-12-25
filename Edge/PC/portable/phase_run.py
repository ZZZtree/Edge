from frozen_collect import *
from brain.frozen import Memory,schedule
from brain.rank import train,order
os.environ['REQUEST_LOG']='phase_calls.jsonl'
from edgeharness import backend as e
dst=out.parent
def episode(i,g,c,models,cam,mem,w):
 idx=i*6+g
 rng=np.random.default_rng(121120+idx)
 pose=(g,g<3,int(rng.integers(-55,56)),*rng.integers(-21,22,2).tolist())
 h=[sim.prepare(i,c,m,pose) for m in models]
 name=names[idx]
 dag={'view1':[],'view2':[],'plan':['view1','view2']}
 done=[];events=[];attempted=[];rev=0
 r=dict(idx=idx,name=name,pose=pose,dag=dag,steps=done,events=events,ok=False)
 while len(done)<16:
  seq=[t for t,deps in dag.items() if t not in done and set(deps)<=set(done)]
  if not seq:break
  n=seq[0];done.append(n)
  if n.startswith('view'):
   if n=='view2':
    sim.mj.mj_step(h[0].m,h[0].d)
    sim.mj.mj_step(h[1].m,h[1].d)
   xyz,bb,dt=cam.read(h[0],None)
   if bb[2] and np.linalg.norm(xyz[:2]-bb[2])<=3:xyz[:2]=(xyz[:2]+np.array(bb[2]))/2
   old=mem.locate(name,idx,5) if n=='view2' else None
   if old and np.linalg.norm(xyz-old)<5:xyz=(xyz+old)/2;r['linked']=True
   mem.observe(name,idx,xyz.tolist())
   r['v']=dict(xyz=xyz.tolist(),height=float(np.mean([a[1] for a in cam.dims[:2]])))
   r['dims']=cam.dims
  elif n.startswith('plan'):
   if not attempted:
    prior=order(r,w)[0];r['prior']=prior
    def run(k,pre):
     j=int(k=='A')
     goal,cmd=sim.target(r['v'],bool(j),0)
     assert tuple(cmd)==adapter.POSES['side_grasp' if j else 'pinch']
     return sim.run(h[j],bool(j),goal,cmd,preview=pre)
   state=dict(task='提起并平移100mm',body='Marvin右手',joint_rad=h[0].d.qpos[3:23].round(2).tolist(),object=name,pose='直立' if g<3 else '横放',obs=r['v'],wh=r['dims'],recent=list(mem.events)[-2:],history=mem.get('success:'+name+str(g<3)),rank=prior)
   k=e.ask(6+rev,idx,'A侧握 B两指捏 R采纳小模型推荐 X放弃。参考历史和反馈，避免重复已失败手势。仅输出一个字母。',json.dumps(state,ensure_ascii=False),'root ::= [ABRX]' if not rev else 'root ::= [ABX]',None).strip()
   events.append(['decision',k])
   if k=='R':k=prior
   if k=='X':break
   if k in attempted:k=next(t for t in 'AB' if t not in attempted);events.append(['guard',k])
   if not attempted:r['direct']=verified(run(k,False))
   attempted.append(k);dag['preview'+str(rev)]=[n]
  elif n.startswith('preview'):
   p=run(k,True);events.append([k,p['status'],p['pass0']])
   if p['pass0']:dag['execute']=[n]
   elif len(attempted)<2:
    mem.put('failure:'+str(idx),[k,p['status'],p['touch']])
    rev+=1;dag['plan'+str(rev)]=[n]
  elif n=='execute':
   r['result']=run(k,False);dag['verify']=[n]
  elif n=='verify':
   r['ok']=verified(r['result'])
   if r['ok']:mem.put('success:'+name+str(g<3),k)
 assert events and set(done)==set(dag)
 mem.put('episode:'+str(idx),[attempted,r['ok']])
 return r
try:
 cfg=train(list(map(json.loads,(out/'paired.jsonl').read_text().splitlines())))
 (dst/'rank.json').write_text(json.dumps(cfg))
 mem=Memory(dst/'phase.db')
 names={r['idx']:r['name'] for r in sim.rows('runs')}
 with (dst/'phase_run.jsonl').open('w') as f:
  for i in items:
   c,m=sim.shapes(i);cam=Camera(m[0])
   try:
    for g in (1,4,2):
     r=episode(i,g,c,m,cam,mem,cfg['weights'])
     print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
   finally:cam.close()
finally:e.f.close();e.s.close();e.x.close()

