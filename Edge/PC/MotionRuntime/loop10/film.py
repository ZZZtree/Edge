from controller import *
F={r['meta']['idx']:r for r in rows('feedback')}
selected=[200,56,152,98]
with (root/'films.jsonl').open('w') as f:
 for b,ym,k in states():
  idx=k['idx']
  if idx not in selected:continue
  rec=F[idx];seq=rec['steps']
  clips=[]
  for n,v in enumerate(seq):
   clips.append((n,v,False))
  if rec['live']:clips.append((len(seq)-1,seq[-1],True))
  for ci,(n,v,live) in enumerate(clips):
   r,h,m=attempt(b,ym,v['i'],v['action'],live,True)
   assert (r['status']==rec['status']) if live else r['reason']==v['reason']
   m.vis.global_.orthographic=1;m.vis.global_.fovy=.34 if k['c']!=6 else .42;m.vis.map.znear=.001;m.vis.quality.offsamples=2
   opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[1,1,0,0,0,0]
   cam=mj.MjvCamera();cam.orthographic=1;cam.distance=1;cam.azimuth=125;cam.elevation=-22
   cam.lookat[:]=h[0][1][-7:-4]+np.array([.023,0,.065])
   rr=mj.Renderer(m,height=360,width=480)
   frames=[];d=mj.MjData(m)
   try:
    for ix,(t,q,z) in enumerate(h):
     if ix%2 and ix!=len(h)-1:continue
     d.qpos[:]=q;mj.mj_forward(m,d)
     im=Image.new('RGB',(960,360))
     for j in range(2):
      cam.azimuth=125 if j==0 else 90;cam.elevation=-22 if j==0 else -89
      rr.update_scene(d,camera=cam,scene_option=opt)
      im.paste(Image.fromarray(rr.render()),(480*j,0))
     name=f'm{idx}_{ci}_{t}.jpg';im.save(root/name,quality=86)
     frames.append([int(t),float(z),name])
   finally:rr.close()
   print(json.dumps(dict(idx=idx,item=k['item'],n=n+1,live=live,v=v,result=rec['status'] if live else r['reason'],frames=frames),ensure_ascii=False),file=f,flush=True)
   print(idx,ci,len(frames),flush=True)
  if idx==98:break
