from angle_rsi import AngleArm,read,reset,suggest,configure,attempt,sizes
from brain_stack import decode,match
from concurrent.futures import ProcessPoolExecutor
import range_run,numpy as np,json,sys
from pathlib import Path
D=Path(__file__).resolve().parent
def load(n):return list(map(json.loads,open(D/n)))
dims=[(101,19,82),(102,34,99),(103,49,121),(5,32,96)]
asks=['把眼前那件东西拿稳，往上提十厘米，再向右挪十厘米，别放开。','帮我搬一下，先升高100毫米，接着右移100毫米，保持抓紧。','先提起一分米，再往右送一分米，拿住别松手。','夹好目标，向上10cm，接着朝右10cm，最后保持。']
def scene(k):
 i,w,l=dims[k//4];sizes[i]=(w,l)
 rng=np.random.default_rng(9204731+k)
 ang=[-18,24,-46,64][k%4]
 pos=[0,False,ang,*rng.integers(-38,39,2).tolist()]
 arm=rng.uniform(-.05,.05,7).tolist()
 b=AngleArm(i)
 o=reset(b,pos,9204731+k,arm)
 return b,dict(k=k,i=i,w=w,l=l,angle=ang,pos=pos,arm=arm,obs=o,seed=9204731+k,cmd=asks[(k+k//4)%4])
def prepare():
 sys1=load('aligned.jsonl')[0]['system']
 sys2=load('hybrid_input.jsonl')[0]['system']
 with open(D/'film_req.jsonl','w') as f,open(D/'film_obs.jsonl','w') as g:
  for k in range(16):
   b,r=scene(k);o=r['obs']
   print(json.dumps(r,ensure_ascii=False),file=g,flush=True)
   if o and o['flat']:
    desc=f'横放红色物体，宽{round(o["width"])}毫米，长{round(o["length"])}毫米，朝向{round(o["yaw"])}度。'
    geom=configure(b,o,2)
    for m,sysmsg,u in [('intent',sys2,desc+r['cmd']+'当前手型建议'+('捏' if geom=='B' else '握')),('plan',sys1,desc+r['cmd'])]:
     print(json.dumps(dict(k=k,mode=m,system=sysmsg,user=u),ensure_ascii=False),file=f,flush=True)
   b.close()
class Record(range_run.Servo):
 def snap(self):
  self.frames.append([len(self.timings),getattr(self,'stage',None),self.d.qpos.copy().tolist()])
 def step(self,d,q):
  super().step(d,q)
  if (len(self.timings)+1)%40==0:self.snap()
 def test(self,commit=False):
  self.frames=[];self.snap()
  z=super().test(commit);self.snap()
  z['frames']=self.frames
  return z
def run(k):
 range_run.Servo=Record
 req=load('film_req.jsonl');pred=load('film_out.jsonl')[1:]
 assert len(req)==len(pred)
 b,r=scene(k);o=r['obs']
 assert o==load('film_obs.jsonl')[k]['obs']
 cache={}
 if o and o['flat']:
  hand=configure(b,o,2)
  vec=[[0]*6]+[list(x[3]) for x in suggest(o,read('pool'))]
  for a,z in zip(req,pred):
   if a['k']!=k:continue
   assert a['user']==z['user'] and z['status']=='ready'
   raw=z['raw'];code=decode(raw)
   h=(hand if raw=='搬' else None) if a['mode']=='intent' else (code.removeprefix('I')[2] if match(code,'X') and (not code.startswith('I') or b.observe(b.d)) else None)
   r[a['mode']]=dict(raw=raw,hand=h,ms=z['ms'])
   if h and h not in cache:
    assert reset(b,r['pos'],r['seed'],r['arm'])==o
    rec=cache[h]=dict(trials=[],ok=False)
    for v in vec:
     q=attempt(b,o,v,hand=h);q['v']=v
     rec['trials'].append(q)
     if q['accept']:
      act=attempt(b,o,v,True,hand=h)
      rec.update(actual=act,ok=act['accept'] and act['audit_ok']);break
     if q['reason']=='target_changed':break
 r['runs']=cache
 (D/f'film{k:02}.json').write_text(json.dumps(r,ensure_ascii=False,default=int))
 b.close()
 print(k,{h:v['ok'] for h,v in cache.items()},flush=True)
if __name__=='__main__':
 if sys.argv[1]=='prep':prepare()
 else:
  with ProcessPoolExecutor(4) as pool:list(pool.map(run,range(16)))
