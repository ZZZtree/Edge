from trials import *
from PIL import Image
def rows(name):return list(map(json.loads,(out/(name+'.jsonl')).read_text().splitlines()))
def capture(m,c,r,tag):
 path=out/tag;path.mkdir(exist_ok=True)
 opt=mj.MjvOption();opt.sitegroup[:]=0;opt.geomgroup[:]=[0,1,0,0,0,0]
 m.vis.global_.orthographic=1
 span=[.48,.43,.36][c];m.vis.global_.fovy=span
 m.vis.map.znear=.001
 cams=[]
 for azi,elev in [(132,-29),(90,-90),(90,0)]:
  cam=mj.MjvCamera();cam.azimuth=azi;cam.elevation=elev;cam.distance=1.;cam.lookat[:]=[0,0,[.15,.105,.105][c] if elev!=-90 else 0];cam.orthographic=1
  cams.append(cam)
 with mj.Renderer(m,height=270,width=360) as rend:
  def observe(m,d,b,record):
   rec=[]
   for j,cam in enumerate(cams):
    rend.update_scene(d,camera=cam,scene_option=opt)
    rend.enable_segmentation_rendering()
    seg=rend.render();rend.disable_segmentation_rendering()
    valid=(seg[:,:,1]==mj.mjtObj.mjOBJ_GEOM)&(seg[:,:,0]>=0)
    obj=valid&(m.body_rootid[m.geom_bodyid[np.maximum(0,seg[:,:,0])]]==b)
    y,x=np.nonzero(obj)
    rec.append(None if len(x)<6 else [int(x.min()),int(y.min()),int(x.max()),int(y.max()),len(x)])
    Image.fromarray(rend.render()).save(path/f"{record['t']}_{j}.jpg",quality=85)
   record['boxes']=rec
  a=trial(m,c,r['key'],r['wrist'],observe)
  for h in a['history']:
   side=h['boxes'][2];initbox=a['history'][0]['boxes'][2]
   h['image_dz']=None if not side or not initbox else round(((initbox[1]+initbox[3])-(side[1]+side[3]))*.5*span*1000/270,1)
  a['tag']=tag;a['pose']=r['pose']
  print(tag,a['ok'],a['min_mm'],a['history'][0]['boxes'],flush=True)
  return a
if __name__=='__main__':
 with (out/'views.jsonl').open('w') as f:
  for c in range(3):
   m=build(c)
   r=next(r for r in rows('trials') if r['pose']==1 and r['c']==c)
   a=capture(m,c,r,'direct'+str(c))
   assert a['min_mm']==r['min_mm']
   print(json.dumps(a,ensure_ascii=False),file=f,flush=True)

