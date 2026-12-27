from pathlib import Path
import numpy as np,cv2,time,json
from dualloop.color_perception import detect as original
from vision import detect,evidence,project
from yolo import Detector
cv2.setNumThreads(1)
root=Path(__file__).parent
def timed(fn,*args):
 t=time.perf_counter_ns()
 x=fn(*args)
 return x,(time.perf_counter_ns()-t)/1e6
def boxes(truth,names,cam):
 # Offline scoring only. Axis-aligned bounding envelope of horizontal cylinders.
 for k,(x,y,z) in zip(names,truth):
  if abs(z+210.5)>4:continue
  half=175 if k.startswith('t') else 50
  pts=np.array([project(cam,[x+dx,y+dy,z+dz]) for dx in (-24.5,24.5) for dy in (-half,half) for dz in (-24.5,24.5)])
  yield np.r_[pts.min(0),np.ptp(pts,axis=0)]
def matches(gt,det):
 free=list(gt);count=0
 for a in det:
  if not free:break
  a=np.array(a[:4]);b=np.array(free)
  inter=np.maximum(0,np.minimum(a[:2]+a[2:],b[:,:2]+b[:,2:])-np.maximum(a[:2],b[:,:2])).prod(1)
  iou=inter/(np.prod(a[2:])+b[:,2:].prod(1)-inter+1e-10)
  if iou.max()>=.5:free.pop(iou.argmax());count+=1
 return count
def quality(pairs,truth,names):
 used=set();err=[];bad=0
 for o,allow in pairs:
  if not allow:continue
  candidates=[(np.hypot(x-o.x,y-o.y),k) for (x,y,z),k in zip(truth,names) if k not in used and abs(z+210.5)<4 and ('orange' if k.startswith('t') else 'blue' if k.endswith('0') else 'green')==o.hue]
  if candidates and min(candidates)[0]<15:
   dist,k=min(candidates);err.append(dist);used.add(k)
  else:bad+=1
 return len(err),bad,err
def track(prev,im,pts):
 gray=cv2.cvtColor(im,cv2.COLOR_RGB2GRAY)
 if not len(pts):return gray,[]
 a=np.array(pts,np.float32).reshape(-1,1,2)
 b,ok,_=cv2.calcOpticalFlowPyrLK(prev,gray,a,None,winSize=(21,21),maxLevel=2)
 c,back,_=cv2.calcOpticalFlowPyrLK(gray,prev,b,None,winSize=(21,21),maxLevel=2)
 return gray,[(i,p) for i,p in enumerate(b[:,0]) if ok[i] and back[i] and np.linalg.norm(c[i]-a[i])<1.5]
d=Detector()
files=sorted(root.glob('s_*.npz'))
assert len(files)==144
for _ in range(6):
 v=np.load(files[0]);im=v['rgb'][0];original(im,True);detect(im,True);d(im)
rows=[]
for i,path in enumerate(files):
 v=np.load(path);views=v['rgb'];cams=v['cams'];im=views[0]
 row=dict(frame=path.stem)
 results={}
 for key,fn in ([('base',original),('fast',detect)][::1 if i%2 else -1]):
  results[key],row[key]=timed(fn,im,True)
 row['same']=results['base']==results['fast']
 obs=results['fast']
 pairs,row['wrist']=timed(evidence,obs,views,cams)
 preds=[]
 for j,image in enumerate(views):
  pred,row[f'y{j}']=timed(d,image);preds.append(pred)
 row['y3']=sum(row[f'y{j}'] for j in range(3))
 row['fusion']=row['fast']+row['wrist']
 row['hybrid']=row['fusion']+row['y0']
 if i%24:
  (gray,tracked),row['lk']=timed(track,gray,im,pts)
  current=[project(cams[0],(o.x,o.y,-235+o.diameter/2)) for o,_ in pairs]
  row['lk_total']=len(pts)
  row['lk_agree']=sum(any(np.linalg.norm(p-q)<6 for q in current) for _,p in tracked)
 else:gray=cv2.cvtColor(im,cv2.COLOR_RGB2GRAY)
 pts=[project(cams[0],(o.x,o.y,-235+o.diameter/2)) for o,_ in pairs]
 truth,names=v['truth'],v['names']
 gt=list(boxes(truth,names,cams[0]))
 row['n']=len(gt)
 row['raw']=quality([(o,True) for o,_ in pairs],truth,names)
 row['verified']=quality(pairs,truth,names)
 row['yhits']=matches(gt,preds[0]);row['proposals']=len(preds[0])
 row['yhits25']=matches(gt,[p for p in preds[0] if p[4]>=.25])
 rows.append(row)
d.close()
(root/'rows.json').write_text(json.dumps(rows,default=float))
for k in ['base','fast','wrist','fusion','lk','y0','y3','hybrid']:
 print(k,np.percentile([r[k] for r in rows if k in r],[50,95,99]))
for k in ['same','n','proposals','yhits','yhits25','lk_total','lk_agree']:print(k,sum(r.get(k,0) for r in rows))
for k in ['raw','verified']:
 print(k,sum(r[k][0] for r in rows),sum(r[k][1] for r in rows),np.percentile([e for r in rows for e in r[k][2]],[50,95]))
