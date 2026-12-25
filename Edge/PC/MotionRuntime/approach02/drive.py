from scene02 import *
directions=['右','左','前','后','上','下']
def describe(e):
 return [directions[2*i+int(v<0)]+('大步' if abs(v)>21 else '小步') for i,v in enumerate(e) if abs(v)>8]
def drive(m,cam,c,mode,agent,start=None):
 a=spawn(m,c,starts[c] if start==None else start)
 path=[];end='limit';last=None
 for n in range(11):
  tag=f'{mode}_{c}_{n}'
  try:r=read(a,cam,tag)
  except RuntimeError:
   end='occluded';break
  path.append(r)
  e=r['est'];orders=describe(e)
  r['directions']=orders
  if not orders:
   end='arrived';break
  if n==10:break
  if mode=='rule':raw=' '.join(orders)
  elif mode=='single':raw=orders[0]
  else:raw=agent(c,n,e,orders)
  r['raw']=raw;delta=np.zeros(3)
  if raw=='停止':end='early_stop';break
  for cmd in raw.split():
   i=directions.index(cmd[0]);delta[i//2]=(1 if i%2==0 else -1)*(30 if cmd[1:]=='大步' else 12)
  if np.max(abs(a.pos*1000+delta-[-140,-22,155+width[c]/2]))>85:end='bounds';break
  if last is not None and np.array_equal(last,-delta):end='oscillation';break
  r['move']=delta.tolist();a.move(210,delta);a.move(60);last=delta
  if a.desk or a.trace[-1][1]:end='collision';break
 return a,dict(c=c,mode=mode,status=end,success=bool(end=='arrived' and r['mm']<=15),path=path)
def run(mode,agent,after=None):
 with (root/(mode+'.jsonl')).open('w') as f:
  for c in [2,4,0,3,1,5]:
   m=build(c);cam=Camera(m)
   try:
    a,r=drive(m,cam,c,mode,agent)
    print('RESULT',mode,c,r['status'],r['path'][-1]['mm'],flush=True)
    if r['success'] and after:after(a,cam,r)
    print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
   finally:cam.close()
if __name__=='__main__':run('rule',None)
