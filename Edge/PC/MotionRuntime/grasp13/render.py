from sim import *
import bisect
def good(r):return bool(r and r['status']=='成功')
def renderone(m,c,a,v,s,dx):
 rec,h=trial(a,v,s,dx,film=True)
 global rr
 d=copy.copy(a.d);out=[]
 cam=mj.MjvCamera();cam.orthographic=1;cam.distance=1
 cam.azimuth=120;cam.elevation=-20
 cam.lookat[:]=[v['xyz'][0]/1000+.02,v['xyz'][1]/1000,.103+v['xyz'][2]/1700]
 for n,(t,q,z) in enumerate(h):
  if n%2 and n!=len(h)-1:continue
  if t<240 and t!=0:continue
  d.qpos[:]=q;mj.mj_forward(m,d)
  rr.update_scene(d,camera=cam,scene_option=opt)
  out.append((t,round(float(z),1),Image.fromarray(rr.render())))
 return rec,out
allruns=rows('runs');assert len(allruns)==132
with (root/'film.jsonl').open('w') as f:
 for i in [4,1,5,8,2,6,0,3,7,9,10,11,12,13,14,15,16,17,18,19,20,21]:
  c,models=shapes(i)
  cases=[k for k in allruns if k['i']==i]
  ids=[0,3] if i<16 or i in (16,17) else [0]
  for side in [0,1]:
   if not any(good(cases[g]['rr'][side]['direct']) for g in ids):
    g=next((g for g,k in enumerate(cases) if good(k['rr'][side]['direct'])),None)
    if g!=None:ids.append(g)
  slots=[(g,False) for g in ids]
  extra=next((g for g,k in enumerate(cases) if any(good(r['live']) and not good(r['direct']) for r in k['rr'])),None)
  if extra!=None:slots.append((extra,True))
  db={}
  for s,m in enumerate(models):
   m.vis.global_.orthographic=1;m.vis.global_.fovy=.365 if c not in [0,6,7] else .43;m.vis.map.znear=.001;m.vis.quality.offsamples=2
   opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[1,1,0,0,0,0]
   rr=mj.Renderer(m,height=360,width=480)
   try:
    for g,extra in slots:
     k=cases[g];a=prepare(i,c,m,k['pose'])
     expected=k['rr'][s]
     dx=expected['shift'] if extra and expected['shift']!=None else 0
     ref=expected['live'] if dx else expected['direct']
     r,h=renderone(m,c,a,k['v'],s,dx)
     assert r['status']==ref['status'] and abs(r['z']-ref['z'])<.01,(k['idx'],s,ref,r)
     db[g,extra,s]=h
   finally:rr.close()
  for g,extra in slots:
   k=cases[g];idx=k['idx'];pair=[db[g,extra,s] for s in [0,1]]
   frames=[];stop=[h[-1][0] for h in pair]
   for t in sorted(set([0,*stop]+list(range(240,max(stop),80)))):
    im=Image.new('RGB',(960,360));z=[]
    for j,h in enumerate(pair):
     n=bisect.bisect_right([v[0] for v in h],t)-1
     im.paste(h[n][2],(480*j,0));z.append(h[n][1])
    name=f'v{idx}_{int(extra)}_{t}.jpg';im.save(root/name,quality=87)
    frames.append([t,*z,name])
   print(json.dumps(dict(idx=idx,extra=extra,stop=stop,frames=frames)),file=f,flush=True)
   print(idx,k['name'],extra,len(frames),flush=True)
