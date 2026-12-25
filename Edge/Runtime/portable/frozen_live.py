from frozen_collect import *
from brain.frozen import Memory,dispatch,graph,schedule
os.environ['REQUEST_LOG']='frozen/liveasks.jsonl'
from edgeharness import backend as e
def live():
 mem=Memory(out/'live.db')
 old={r['idx']:r for r in sim.rows('runs')}
 for n,i in enumerate(items):
  c,models=sim.shapes(i)
  camera=Camera(models[0])
  try:
   for g in [1,4]:
    idx=6*i+g
    rng=np.random.default_rng(99110+idx)
    pose=(g,g<3,int(rng.integers(-55,56)),*rng.integers(-21,22,2).tolist())
    hands=[sim.prepare(i,c,m,pose) for m in models]
    xyz,bb,ms=camera.read(hands[0],None)
    if bb[2] and np.linalg.norm(xyz[:2]-bb[2])<=3:xyz[:2]=(xyz[:2]+np.array(bb[2]))/2
    name=old[idx]['name']
    mem.observe(name,idx,xyz.tolist())
    v=dict(xyz=mem.locate(name,idx),height=float(np.mean([a[1] for a in camera.dims[:2]])))
    def run(k,pre):
     j=int(k[0]=='A')
     goal,cmd=sim.target(v,bool(j),0)
     assert tuple(cmd)==adapter.POSES['side_grasp' if j else 'pinch']
     return sim.run(hands[j],bool(j),goal,cmd,preview=pre)
    p=e.ask(4,idx,'选择抓取工具。A侧握，B从上方两指捏。只返回一个字母。',f"{name}，{'直立' if g==1 else '横放'}，高度{v['height']:.0f}毫米，提起平移。",'root ::= "A" | "B"',None).strip()
    direct=run(p,False)
    order=p+('B' if p=='A' else 'A')
    res=dispatch(order,lambda k:run(k,True),lambda k:run(k,False),verified,(0,))
    mem.put('task:'+str(idx),res)
    yield dict(idx=idx,name=name,pose=pose,v=v,p=p,direct=direct,baseline=verified(direct),res=res)
  finally:camera.close()
try:
 for a in map(json.loads,(out/'asks.jsonl').read_text().splitlines()):
  if a['level']!=3:continue
  i=a['case'];s=json.loads(a['user'])
  e.ask(5,i,'根据要求的放入顺序选首件。A代表P先，B代表Q先。只输出A或B。',a['user'],'root ::= "A" | "B"',None)
 with (out/'live.jsonl').open('w') as f:
  for r in live():print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
finally:e.f.close();e.s.close();e.x.close()

