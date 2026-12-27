from env7 import *
import tarfile
G=Path(os.environ['G']);paths=[F/'8202base',F/'8202fm',F/'8202ppo',F/'8203ppo',G/'8203m6']
w=setup(8202,2,span=10,rgb=True);rig=ColorRig(w);rig.rr.close();w.m.vis.global_.offwidth=800;w.m.vis.global_.offheight=700
cam=mj.MjvCamera();mj.mjv_defaultCamera(cam);cam.lookat[:]=[.445,.04,-.13];cam.distance=.83;cam.elevation=-58;cam.azimuth=0
with mj.Renderer(w.m,width=800,height=660) as rr:
 for j,p in enumerate(paths):
  if j<3:continue
  q=np.load(p/'replay.npz')['q']
  for ix in (range(349,575) if len(sys.argv)>1 else [394,404,489,554]):
   w.d.qpos[:]=q[min(ix,566 if j==4 else (565 if j==2 else len(q)-1))];mj.mj_forward(w.m,w.d)
   rr.update_scene(w.d,camera=cam if j<3 else 'view2');im=rr.render()
   cv2.imwrite('/dev/shm/fmovie/%d_%d.jpg'%(j,ix),cv2.cvtColor(im,cv2.COLOR_RGB2BGR),[1,93])
  print(j,flush=True)
if len(sys.argv)==1:
 rows=[np.hstack([cv2.resize(cv2.imread('/dev/shm/fmovie/%d_%d.jpg'%(j,i)),(360,297)) for i in (394,404,489,554)]) for j in (0,2,3,4)]
 cv2.imwrite(str(G/'preview8.jpg'),np.vstack(rows))
else:
 with tarfile.open(G/'head.tar','w') as tar:
  for f in Path('/dev/shm/fmovie').glob('[34]_*.jpg'):tar.add(f,arcname=f.name)
