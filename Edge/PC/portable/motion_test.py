from motion.runtime import *
import json,time
from pathlib import Path
def move(id,s,x,**kw):return Request(id,'joint',s,(0.,x,0.,0.,0.,0.,0.),**kw)
out=Path(__file__).parent/'results'
out.mkdir(exist_ok=True)
a=Runtime()
report={}
def stats(x):return dict(n=len(x),median=float(np.median(x)),p99=float(np.percentile(x,99)),maximum=float(max(x)))
def timed(fn):
 t=clock();result=fn();return result,(clock()-t)*1000
def test():
 for par in [False,True]:
  times=[];sims=[];steps=[];errors=[]
  for x in [-.35,-.65,-.95,-1.15]:
   a.reset();a.invalidate()
   req=[move('out'+s,s,x) for s in 'lr']+[move('back'+s,s,0.,deps=('outl','outr')) for s in 'lr']
   res,dt=timed(lambda:a.run(req,parallel=par))
   assert all(z=='done' for z in res['status'].values()),res
   times.append(dt);sims.append(res['sim']);steps+=a.timings
   errors.append(float(np.max(abs(a.d.qpos-a.a.home))))
  report['parallel' if par else 'serial']=dict(sim=sims,wall_ms=times,step_us=stats(steps),end_rad=errors)
  print(par,report['parallel' if par else 'serial'],flush=True)
 a.reset()
 x=a.run([move('left','l',-1.9),move('right','r',-1.9),move('park','l',0,priority=4,deps=('left',))])
 print(x)
 assert x['events'][0][0]=='serialize' and set(x['status'].values())=={'done'}
 report['conflict']=x
 a.reset()
 x=a.run([move('low','l',-.2,resources=('desk',)),move('high','r',-.3,resources=('desk',),priority=2),move('late','l',-.6,deadline=.1),move('blocked','l',0,deps=('late',))])
 assert x['events'][0][1]==['high'] and len(x['events'])==2 and x['status']['late']=='deadline' and x['status']['blocked']=='blocked',x
 report['lease']=x
 a.reset()
 try:a.run([move('cycle','r',1,deps=('cycle',))])
 except Reject:pass
 else:assert False
 x=a.run([Request('far','pose','r',(2,0,0,1,0,0,0)),move('limit','r',4)])
 assert x['sim']==0 and 'done' not in x['status'].values()
 report['reject']=x
 a.reset()
 x=a.run([move('arm','r',-.4),Request('finger','finger','r',(.1,)*20)])
 print(x)
 assert len(x['events'][0][1])==2 and set(x['status'].values())=={'done'}
 report['hand']=x
 a.reset()
 q=a.command.copy();q[28]=-.675;a.a.fk(q);pos=a.a.pose('r')[0]
 def obstacle(root):
  ET.SubElement(root.find('worldbody'),'geom',name='obstacle',type='sphere',size='.055',pos=' '.join(map(str,pos)))
 b=Runtime(obstacle)
 x=b.run([move('avoid','r',-1.35)])
 assert x['events'][0][0]=='detour' and x['status']['avoid']=='done',x
 report['obstacle']=x
 a.reset()
 x=a.revise(move('out','r',-1.25),.42,lambda obs:move('return','r',-.15))
 assert x['status']['return']=='done' and abs(a.d.qpos[28]+.15)<.01
 report['interrupt']=x
 a.reset()
 pose=np.array([.35,-.8,.1,-.8,0.,0.,0.])
 home=Request('ready','joint','r',tuple(pose))
 assert a.run([home])['status']['ready']=='done'
 def target(q):
  a.a.fk(q);return np.concatenate(a.a.pose('r'))
 q=a.command.copy();q[28]-=.15
 goal=target(q);r=Request('target','pose','r',tuple(goal))
 times=[];warm=[]
 for _ in range(30):
  a.invalidate();p,t=timed(lambda:a.plan(r,a.command));times.append(t)
  cached,w=timed(lambda:a.plan(r,a.command));warm.append(w)
  assert cached is p
 report['cache_ms']=dict(cold=stats(times),warm=stats(warm))
 x=a.run([r]);assert x['status']['target']=='done',x
 report['cache_final_mm']=float(np.linalg.norm(target(a.d.qpos)[:3]-goal[:3])*1000)
 x=a.run([Request('roll','wrist','r',(.6,))]);assert x['status']['roll']=='done',x
 report['roll']=x
 a.reset()
 p=a.plan(move('test','r',-1.1),a.command)
 p=np.vstack([a.command,p])
 deriv=[]
 for _ in range(3):
  p=np.diff(p,axis=0)/a.dt;deriv.append(float(np.max(abs(p))))
 assert np.all(np.array(deriv)<=[1.6,5,40])
 report['peaks']=deriv
 a.reset()
 p=a.plan(move('test','r',-.7),a.command)
 it=stream(p,lambda:a.revision);next(it);a.invalidate()
 try:next(it)
 except Reject:pass
 else:assert False
 report['stale_rejected']=True
 for parallel in (False,True):
  waits=[];dur=[]
  for _ in range(3):
   a.reset()
   def cycle():
    last=clock()
    for part in stream(p,lambda:a.revision,block=50,overlap=parallel,delay=.003):
     waits.append((clock()-last)*1000)
     for q in part:a.step(a.d,q)
     last=clock()
   dur.append(timed(cycle)[1])
  report['buffer'+str(parallel)]=dict(wall=dur,wait_ms=stats(waits),wait_per_run=sum(waits)/3)
 a.reset()
 w=a.playback(np.vstack([p,np.tile(p[-1],(5000-len(p),1))]),pace=True)
 report['paced']=dict(lateness_ms=stats(w),late=sum(t>1 for t in w),step_us=stats(a.timings))
if __name__=='__main__':
 test()
 (out/'motion.json').write_text(json.dumps(report,indent=2))
 print('PASS')

