from hand import *
from PIL import Image
m=build();d=init(m)
cam=mj.MjvCamera();cam.azimuth=90;cam.elevation=-38;cam.lookat[:]=[.122,0,.431];cam.distance=.37
opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
rend=mj.Renderer(m,height=360,width=480)
def run(key,i):
 d=init(m)
 for t in range(160):step(m,d,close(key,(t+1)/110))
 a=np.rad2deg(d.qpos[:20]).reshape(5,4)
 gaps=[mj.mj_geomDistance(m,d,tip(m,d,0),tip(m,d,j),1,None)*1000 for j in range(1,5)]
 rend.update_scene(d,camera=cam,scene_option=opt)
 Image.fromarray(rend.render()).save(out/f'air{i}.png')
 return dict(key=key,pose=i,actual=a.round(1).tolist(),gaps=np.round(gaps,2).tolist())
cache={}
try:
 with (out/'air.jsonl').open('w') as f:
  for r in inputs():
   if r['level']==4:continue
   key=parse(r['raw'])
   if key not in cache:cache[key]=run(key,len(cache))
   print(json.dumps(dict(**cache[key],level=r['level'],case=r['case']),ensure_ascii=False),file=f)
  print([(a['pose'],a['key'],a['gaps']) for a in cache.values()])
finally:rend.close()
