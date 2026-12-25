from brain_trial import *
class Extended(RGBBench):
 def observe(self,d):
  return detect(self.capture(d),self.seed,x_limit=.255)
class Guarded(Program):
 def __init__(self,*a,**kw):
  super().__init__(*a,**kw)
  self.counts={};self.bad=0;self.checks=[]
 def plan(self,r,start):
  if r.skill=='descend':
   fresh=self.b.observe(self.d)
   if not fresh or np.linalg.norm(np.subtract(fresh['xyz'][:2],self.obs['xyz'][:2]))>.012:
    raise Reject('target_changed')
  return super().plan(r,start)
 def step(self,d,q):
  super().step(d,q)
  stage=self.stage
  t=self.counts[stage]=self.counts.get(stage,0)+1
  if stage not in ('lift','carry','hold') or t%80 or (stage=='lift' and t<320):return
  o=self.b.observe(d)
  p=np.subtract(o['xyz'],self.obs['xyz'])*1000 if o else None
  low=100
  if stage=='lift':
   u=min(t/600,1)
   low=100*u*u*(3-2*u)
  failed=p is None or p[2]<low-30
  self.checks.append([stage,t,None if p is None else p.round(1).tolist(),bool(failed)])
  self.bad=self.bad+1 if failed else 0
  if self.bad>=2:
   self.invalidate()
   raise Reject('target_lost' if p is None else 'not_lifted' if stage=='lift' else 'dropped')
 def tracking_error(self):
  err=super().tracking_error()
  if self.stage=='lift':
   o=self.vis[-1]
   if not o:raise Reject('target_lost')
   dp=np.subtract(o['xyz'],self.obs['xyz'])*1000
   if abs(dp[2]-100)>15 or np.linalg.norm(dp[:2])>18:raise Reject('lift_unverified')
  return err
 def test(self,commit=False):
  r=super().test(commit)
  r.update(checks=self.checks,counts=self.counts)
  return r
def probe(guard=True,drop=False,film=None):
 base=Guarded if guard else Program
 class Test(base):
  def step(self,d,q):
   if drop and self.stage=='carry' and len(self.timings)>=2930 or drop and self.stage=='hold':
    q=q.copy();q[34:54]=0
   if film and len(self.timings)%40==0:film(self)
   super().step(d,q)
 return Test
def main():
 with (OUT/'guard.jsonl').open('w') as f:
  for i in [1,3,13,16,4,5]:
   b=Extended(i)
   try:
    tests=[([6,True,8,x,y],'B',True,False) for x in [-100,0,100] for y in [-90,0,90]] if i==1 else []
    if i==1:tests+=[(pose(1,9),'A',True,False)]+[(pose(1,6),'B',guard,True) for guard in [False,True]]
    else:tests.append((pose(i,6),'A',True,False))
    for pos,k,g,drop in tests:
     b.seed=i+100*pos[0];b.reset(dict(pose=pos))
     p=probe(g,drop)(b,b.observe(b.d),'PD'+k+'LXH')
     r=p.test()
     print(i,pos[-2:],drop,r['reason'],r['audit_ok'],r['sim'],r.get('counts'),flush=True)
     print(json.dumps(dict(i=i,pose=pos,drop=drop,guard=g,**r)),file=f,flush=True)
   finally:b.close()
if __name__=='__main__':main()
