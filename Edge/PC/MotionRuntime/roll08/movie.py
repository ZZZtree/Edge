from rol import *
import viewstation
import scene04
scene04.Station=viewstation.Station
a,k=next(cases())
m=a.m;m.vis.global_.orthographic=1;m.vis.global_.fovy=.30;m.vis.map.znear=.001;m.vis.quality.offsamples=2
opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[1,1,0,0,0,0]
cam=mj.MjvCamera();cam.orthographic=1;cam.distance=1
cam.lookat[:]=[.060,.050,.100];cam.azimuth=115;cam.elevation=-15
rr=mj.Renderer(m,height=360,width=480)
db=[]
try:
 for j in [0,2]:
  a.frames=[]
  r=rollout(a,0,j,True)
  assert (r['status']=='成功')==(j==2)
  shift=160 if j else 0
  db.append([(0,a.d.qpos.copy(),0)]+[(t-shift,q,z) for t,q,_,z,h in a.frames if t>shift])
 d=copy.copy(a.d)
 frames=[]
 for t in sorted(set([0,80,160,1465,2270]+list(range(210,2271,50)))):
  im=Image.new('RGB',(960,360));zz=[]
  for j in range(2):
   if t<160 and j:q=a.frames[max(0,t//5-1)][1] if t else a.d.qpos;z=0
   else:_,q,z=db[j][min(max(0,(t-160)//5),len(db[j])-1)]
   d.qpos[:]=q;mj.mj_forward(m,d);rr.update_scene(d,camera=cam,scene_option=opt)
   im.paste(Image.fromarray(rr.render()),(480*j,0));zz.append(float(z))
  name=f'demo{t}.jpg';im.save(root/name,quality=90)
  frames.append([t,*zz,name])
 (root/'frames.json').write_text(json.dumps(frames))
finally:rr.close()
