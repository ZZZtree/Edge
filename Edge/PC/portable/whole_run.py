from whole import *
from brain.frozen import Memory
import paramiko,os
def ask(st):
 t=time.monotonic()
 inp.write(json.dumps(st)+'\n');inp.flush()
 for line in output:
  if line.startswith('RESULT='):
   k=line.strip().split('=')[1];assert k in ['A','B']
   return k,round((time.monotonic()-t)*1000)
 raise RuntimeError('backend disconnected')
def episode(b,r):
 b.reset(r)
 idx=r['idx'];obs=b.observe(b.d)
 if not obs:return dict(idx=idx,ok=False,reason='occlusion')
 history='success:'+r['name']+str(r['pose'][1])
 mem.observe(r['name'],idx,obs['xyz'])
 trace=[];last=None
 for rev in range(2):
  st=dict(idx=idx,item=r['name'],obs=obs,pose='直立' if r['pose'][1] else '横放',joint_rad=b.d.qpos[27:54].round(2).tolist(),wrist=b.d.body('r_arm_link7').xpos.round(4).tolist(),history=mem.get(history),failure=last,rank='B')
  raw,ms=ask(st)
  k=raw if not rev or raw!=trace[0]['k'] else ('B' if raw=='A' else 'A')
  t=time.monotonic()
  pre=b.run(k,obs,True)
  trace.append(dict(raw=raw,k=k,ms=ms,preview=pre,pre_ms=round((time.monotonic()-t)*1000)))
  if pre['ok']:break
  last=[k,pre['why']]
  mem.put('failure:'+str(idx),last)
  for _ in range(20):b.step(b.d,b.start,np.zeros(20))
  obs=b.observe(b.d) or obs
 res=b.run(k,obs,False) if pre['ok'] else None
 ok=bool(res and res['ok'])
 if ok:mem.put(history,k)
 mem.put('episode:'+str(idx),[k,ok])
 return dict(idx=idx,name=r['name'],pose=r['pose'],origin=b.origin.tolist(),obs=obs,trace=trace,result=res,ok=ok)
if __name__=='__main__':
 c=paramiko.SSHClient();c.load_system_host_keys()
 c.connect(os.environ['ROCK_HOST'],username='rock',password=os.environ['ROCK_PASSWORD'])
 ch=c.get_transport().open_session();ch.set_combine_stderr(True);ch.settimeout(100)
 ch.exec_command('bash ~/portable/watch.sh whole_agent')
 inp=ch.makefile_stdin('w');output=ch.makefile('r')
 mem=Memory(root/'results/whole.db');path=root/'results/whole.jsonl'
 done={r['idx'] for r in map(json.loads,path.read_text(encoding='utf8').splitlines())} if path.exists() else set()
 try:
  with path.open('a',encoding='utf8') as f:
   for i in sizes:
    b=Bench(i)
    try:
     for r in rows:
      if r['idx']//6!=i or r['idx'] in done:continue
      z=episode(b,r);print(json.dumps(z,ensure_ascii=False),file=f,flush=True);print(z['idx'],z['ok'],flush=True)
    finally:b.close()
 finally:
  ch.shutdown_write();ch.recv_exit_status();c.close()

