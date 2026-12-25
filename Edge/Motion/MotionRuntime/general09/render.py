from general import *
from PIL import ImageDraw
import bisect

def states(c,m):
 for group,(yaw,dx,dy) in enumerate([(0,0,0),(-30,6,-7),(30,-8,4),(60,4,8)]):
  if group==0 and c<6:
   row=next(v for v in rows('axis') if v['c']==c)
   a=spawn(m,c,starts[c])
   for p in row['path']:
    if 'move' in p:a.move(210,p['move']);a.move(60)
   corr=next(r['delta'] for r in rows('trim') if r['c']==c)
   a.move(220,corr);a.move(60)
  else:
   a=Station(m,c,[-140,-22,35+bottom[c]],(dx,dy),yaw=yaw)
   a.move(280)
  a.peak=[0.,0.,0.];a.cross=0
  for dz in [0,10]:
   b=dup(a);b.stop='';b.branch=True
   b.video=[(0,b.d.qpos.copy(),0.)]
   b.move(400,[0,0,102+max(0,width[c]-31.3)*.8-155-width[c]/2+dz])
   for i in range(3):
    yield b,dict(c=c,g=group,yaw=yaw,dx=dx,dy=dy,item=items[c],grip=grips[i],i=i,dz=dz,idx=c*24+group*6+int(dz/10)*3+i)

def good(v):return v and v['status']=='成功'
allruns=rows('general')
assert len(allruns)==384
with (root/'films.jsonl').open('w') as out:
 for c in [2,14,11,9,8,10,12,15,13,6,7,0,1,3,4,5]:
  by={k['idx']:k for k in allruns if k['c']==c}
  ids=[24*c+2,24*c+14]
  for pred in [lambda r:good(r['live']) and not good(r['base']),lambda r:good(r['base']) and not good(r['live']),lambda r:good(r['live']),lambda r:r['live'] and not good(r['live'])]:
   pick=next((k for k,v in by.items() if pred(v)),None)
   if pick!=None and pick not in ids:ids.append(pick)
  m=build(c)
  m.vis.global_.orthographic=1;m.vis.global_.fovy=.34 if c not in (6,7) else .42;m.vis.map.znear=.001;m.vis.quality.offsamples=2
  opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[1,1,0,0,0,0]
  cam=mj.MjvCamera();cam.orthographic=1;cam.distance=1;cam.azimuth=128;cam.elevation=-22
  rr=mj.Renderer(m,height=360,width=480)
  try:
   for b,meta in states(c,m):
    idx=meta['idx']
    if idx not in ids:continue
    k=by[idx];i=k['i'];sel=k['selected']
    if b.video:original=b.video
    down=original
    end=down[-1][0]
    cam.lookat[:]=down[0][1][-7:-4]+np.array([.017,0,.063])
    d=copy.copy(b.d)
    pair=[]
    for j,which in [(0,'base'),(sel,'live')]:
     hist=down.copy()
     if j!=None and not b.stop:
      r,h=play(b,i,j,True)
      assert r['status']==k[which]['status'] and r['xyz']==k[which]['xyz']
      hist+=[(t+end,q,z) for t,q,z in h[1:]]
     pair.append(hist)
    lastt=max(h[-1][0] for h in pair)
    frames=[];cache={}
    for t in sorted(set(list(range(0,lastt,80))+[end,lastt,pair[0][-1][0],pair[1][-1][0]])):
     im=Image.new('RGB',(960,360));zz=[]
     for j,h in enumerate(pair):
      n=bisect.bisect_right([u[0] for u in h],t)-1
      tt,q,z=h[n];key=q.tobytes();zz.append(round(float(z),1))
      if key not in cache:
       d.qpos[:]=q;mj.mj_forward(m,d)
       rr.update_scene(d,camera=cam,scene_option=opt)
       cache[key]=Image.fromarray(rr.render())
      im.paste(cache[key],(480*j,0))
     name=f'r{idx}_{t}.jpg';im.save(root/name,quality=88)
     frames.append([t,*zz,name])
    print(json.dumps(dict(idx=idx,frames=frames,end=end,stops=[q[-1][0] for q in pair])),file=out,flush=True)
    print(idx,k['item'],len(frames),flush=True)
  finally:rr.close()

