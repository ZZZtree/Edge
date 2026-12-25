from scene04 import *
import copy
from PIL import ImageDraw
from viewstation import Station
def rows(name):return [json.loads(s) for s in (root/(name+'.jsonl')).read_text().splitlines()]
def opp(h):return 'tf' in h and bool(set(h)&{'if','mf','rf','lf'})
def test(a,i,ref,rep):
 c=a.c
 a.cross=0;a.peak=[0.,0.,0.]
 pos=a.d.xpos[a.b].copy()
 rec=dict(c=c,item=items[c],grip=ref['grasp']['grip'],dz=rep,old=ref['grasp']['ok'],chosen=ref['chosen'],stages={},lift=False,carry=False)
 def stage(name,ms,delta=(0,0,0),cmd=None,wait=0):
  a.cross=0;t=time.perf_counter();start=a.d.time
  a.move(ms,delta,cmd)
  if wait:a.move(wait)
  elapsed=(time.perf_counter()-t)*1000
  sim=(a.d.time-start)*1000
  assert abs(sim-ms-wait)<.01
  rec['stages'][name]=dict(cross_samples=a.cross,contacts=a.sides,wrist_z=round(float(a.d.qpos[2]*1000),3),wall=round(elapsed,3),sim=round(sim),peak=list(a.peak),touch=a.trace[-1][1],xyz=((a.d.xpos[a.b]-pos)*1000).round(3).tolist())
 def reason():
  return 'hand_table' if a.desk else ('object_table' if a.peak[2]>=4 else '')
 def held():
  hist=a.trace[-41:]
  return bool(min(z for z,h in hist)>=90 and max(z for z,h in hist)<=110 and sum(opp(h) for z,h in hist)>=39)
 stage('down',400,[0,0,102+max(0,width[c]-31.3)*.8-155-width[c]/2+rep])
 if not reason():
  stage('close',500,cmd=vec([[30,50,0,0,0,45],[30,50,50,0,0,45],[30,40,40,40,40,45]][i]),wait=100)
 rec['gate']=reason() or ('pass' if opp(a.trace[-1][1]) else 'no_opposition')
 rec['extra']=rec['gate']=='pass' and a.peak[0]>=4
 if rec['gate']=='pass':
  stage('lift',500,[0,0,100],wait=205)
  rec['lift']=not reason() and held()
  if rec['lift']:
   x0=a.d.xpos[a.b,:2].copy()
   stage('carry',600,[100,0,0],wait=205)
   err=np.linalg.norm((a.d.xpos[a.b,:2]-x0)*1000-[100,0])
   rec['err']=round(float(err),3)
   rec['carry']=bool(not reason() and held() and err<=15 and all(z>=90 for z,h in a.trace[-161:]))
 rec.update(peak=[round(float(p),3) for p in a.peak],table=reason())
 return rec
refs={(r['c'],r['mode']):r for r in rows('trim')}
with (root/'replay.jsonl').open('w') as f:
 for row in sorted(rows('axis'),key=lambda r:[4,2,5,3,1,0].index(r['c'])):
  c=row['c'];
  cases=[(i,d) for i in [2,0,1] for d in [0,10,5,-5,-10,-15,-20,-25] if (c==4 and i==2) or any(r['c']==c and r['grip']==refs[c,'trim'+str(i)]['grasp']['grip'] and r['dz']==d and r['carry'] for r in rows('scan'))]
  if not cases:continue
  m=build(c);xyz=starts[c];a=Station(m,c,[-140,-22,35+width[c]/2-xyz[2]],xyz[:2])
  for p in row['path']:
   if 'move' in p:a.move(210,p['move']);a.move(60)
  ref=refs[c,'trim0']
  a.move(220,ref['delta']);a.move(60)
  assert round(float(np.linalg.norm(a.d.xpos[a.b]*1000+offset-a.d.qpos[:3]*1000)),2)==ref['post']['mm']
  m.vis.global_.orthographic=1;m.vis.global_.fovy=.30;m.vis.map.znear=.001;m.vis.quality.offsamples=2
  opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[1,1,0,0,0,0]
  cam=mj.MjvCamera();cam.orthographic=1;cam.distance=1
  desk=m.geom('desk').id
  rr=mj.Renderer(m,height=360,width=480)
  try:
   for i,d in cases:
    b=copy.copy(a);b.d=copy.copy(a.d);b.trace=[];b.frames=[]
    b.frames.append((0,b.d.qpos.copy(),0,0,[]))
    rec=test(b,i,refs[c,'trim'+str(i)],d)
    old=next(r for r in rows('scan') if r['c']==c and r['grip']==rec['grip'] and r['dz']==d)
    assert old['peak']==rec['peak'] and old['carry']==rec['carry']
    peak=max(b.frames,key=lambda p:p[2])[0]
    rec['frames']=[];rec['peak_t']=peak
    for t,q,p,z,h in b.frames:
     if t%50 and t not in [peak,b.frames[-1][0],1705]:continue
     b.d.qpos[:]=q;mj.mj_forward(m,b.d)
     im=Image.new('RGB',(960,360))
     for j in [0,1]:
      m.geom_group[desk]=5 if j else 1
      cam.lookat[:]=[xyz[0]/1000+(.03 if c==2 else -.035),xyz[1]/1000,.10]
      cam.azimuth=90 if j else 132;cam.elevation=0 if j else -24
      rr.update_scene(b.d,camera=cam,scene_option=opt)
      im.paste(Image.fromarray(rr.render()),(480*j,0))
     m.geom_group[desk]=1
     ImageDraw.Draw(im).line((480,300,959,300),fill=(255,175,60),width=2)
     name=f'v{c}_{i}_{d}_{t}.jpg';im.save(root/name,quality=90)
     rec['frames'].append([t,round(float(p),2),float(z),h,name])
    print(json.dumps(rec,ensure_ascii=False),file=f,flush=True);print(c,i,peak,flush=True)
  finally:rr.close()
