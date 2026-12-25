from base import *
def rows(k):return list(map(json.loads,(root/(k+'.jsonl')).read_text().splitlines()))
def shapes(i):
 c=min(i,15) if i<16 else 4
 if i>=16:width[c]=[65,15,80,10,45,25][i-16];length[c]=100;bottom[c]=width[c]/2
 else:width[4]=66;length[4]=120;bottom[4]=33
 return c,[build(c,side=bool(s)) for s in range(2)]
def poses(i,c):
 rng=np.random.default_rng(131307)
 canstand=c in [0,1,3,4,5,6,13,14,15]
 for g in range(6):
  up=canstand and g<3
  yaw,dx,dy=(0,0,0) if g in (0,3) and canstand or g==0 else (int(rng.integers(-60,61)),*rng.integers(-22,23,2).tolist())
  yield g,up,yaw,dx,dy
def prepare(i,c,m,pose):
 g,up,yaw,x,y=pose
 return start(m,c,up,yaw,x,y)
def target(v,side,delta):
 x,y,z=v['xyz'];top=z+v['height']/2
 if side:return [x-140+delta,y-63,max(56,z-7)],[30,40,40,40,40,45]
 return [x-144+delta,y-26,max(97,top+67)],[24,40,0,0,0,45]
def trial(a,v,side,delta,preview=False,film=False):
 goal,cmd=target(v,side,delta)
 return run(a,bool(side),goal,cmd,preview=preview,film=film)
def bench(a,v,side):
 p=[];sel=None
 for delta in [0,5,-5]:
  r=trial(a,v,side,delta,True)
  p.append(r)
  if r['pass0']:sel=delta;break
 direct=trial(a,v,side,0)
 result=direct if sel==0 else (trial(a,v,side,sel) if sel!=None else None)
 return dict(pre=p,shift=sel,direct=direct,live=result)
if __name__=='__main__':
 pred=rows('predict')
 assert len(pred)==44
 with (root/'runs.jsonl').open('w') as f:
  for i in [4,1,8,2,5,6,3,0,9,10,11,12,13,14,15,7,16,17,18,19,20,21]:
   c,models=shapes(i);cam=Camera(models[0])
   try:
    for pose in poses(i,c):
     a,b=[prepare(i,c,m,pose) for m in models]
     gap=float(np.linalg.norm(a.d.xpos[a.b]-b.d.xpos[b.b])*1000)
     xyz,bb,ms=cam.read(a,None)
     v=dict(xyz=xyz.tolist(),height=sum(z[1] for z in cam.dims[:2])/2,ms=ms,err=round(float(np.linalg.norm(xyz-a.d.xpos[a.b]*1000)),3))
     modes=[int(pred[i+rev*22]['answer']=='侧握') for rev in (0,1)]
     k=dict(idx=i*6+pose[0],i=i,c=c,name=pred[i]['name'] if i<16 else f'圆柱{int(width[c])}mm',width=width[c],length=length[c],mass=round(1000*models[0].body_mass[a.b],4),pose=pose,v=v,gap=gap,modes=modes)
     rr=[bench(h,v,s) for s,h in enumerate([a,b])]
     k['rr']=rr
     print(json.dumps(k,ensure_ascii=False),file=f,flush=True)
     print(k['idx'],k['name'],v['err'],modes,[(r['direct']['status'],r['shift'],(r['live'] or {}).get('status')) for r in rr],flush=True)
   finally:cam.close()
