import numpy as np,cv2,itertools
def segment(im,box):
 x,y,w,h=box
 if min(w,h)<6 or w>450 or h>240:return None
 a,b=max(x-5,0),max(y-5,0)
 patch=im[b:y+h+5,a:x+w+5]
 if min(patch.shape[:2])<10:return None
 u,v=max(x-a,1),max(y-b,1)
 r=min(x+w-a,patch.shape[1]-1);s=min(y+h-b,patch.shape[0]-1)
 if r-u<5 or s-v<5:return None
 # Local two-class color distance with foreground seeds and border background.
 f=patch[v+(s-v)//3:v+2*(s-v)//3,u+(r-u)//3:u+2*(r-u)//3]
 rgb=np.median(f.reshape(-1,3),0)
 bg=np.median(np.concatenate([patch[0],patch[-1],patch[:,0],patch[:,-1]]),0)
 p=patch.astype(np.float32)
 dist=lambda c: np.sum((p-c.astype(np.float32))**2,axis=2)
 m=(dist(rgb)<dist(bg)).astype('uint8')
 m[:v]=0;m[s:]=0;m[:,:u]=0;m[:,r:]=0
 n,lab,stats,centers=cv2.connectedComponentsWithStats(m)
 if n<2:return None
 i=1+int(np.argmax(stats[1:,4]))
 if stats[i,4]<.25*w*h:return None
 return centers[i]+[a,b],rgb,int(stats[i,4]),(lab==i).astype(np.uint8),a,b
def ray(cam,uv):
 f=300/np.tan(np.deg2rad(cam[-1]/2))
 d=cam[3:12].reshape(3,3)@np.array([(uv[0]-480)/f,(300-uv[1])/f,-1])
 return d/np.linalg.norm(d)
def intersect(cams,obs):
 dirs=[ray(cams[j],o['uv']) for j,o in obs]
 A=np.eye(3)-np.einsum('ni,nj->nij',dirs,dirs)
 if np.linalg.cond(A.sum(0))>150:return None
 origins=np.array([cams[j,:3] for j,o in obs])
 pt=np.linalg.solve(A.sum(0),(A@origins[:,:,None]).sum(0)[:,0])
 if np.any(np.sum((pt-origins)*dirs,axis=1)<0):return None
 error=np.linalg.norm(np.cross(pt-origins,dirs),axis=1).max()
 return pt,error
def fuse(cams,sets):
 for o in sets[0]:
  o.update(xyz=None,views=[0])
 for j in [1,2]:
  proposals=[]
  for i,o in enumerate(sets[0]):
   for k,w in enumerate(sets[j]):
    color=np.linalg.norm(o['color']-w['color'])
    if color>95:continue
    q=intersect(cams,[(0,o),(j,w)])
    if q is None:continue
    pt,err=q
    if err>.012 or not (-.25<pt[2]<.15 and .12<pt[0]<.95 and abs(pt[1])<.75):continue
    proposals.append((err+color*.00012,i,k))
  used=set()
  for _,i,k in sorted(proposals):
   o=sets[0][i]
   if j in o['views'] or k in used:continue
   cand=o.get('match',[(0,o)])+[(j,sets[j][k])]
   pt,err=intersect(cams,cand)
   if err>.014:continue
   used.add(k);o['match']=cand;o['views'].append(j);o['xyz']=pt;o['residual_mm']=round(err*1000,2)
 for o in sets[0]:o.pop('match',None)
 return sets[0]
def instances(im,boxes,prior=None):
 out=[]
 for idx,(name,conf,box) in enumerate(boxes):
  if name in ('robot hand','robot arm','table') or conf<.045:continue
  mask=segment(im,box)
  if mask is None:continue
  uv,color,area,m,a,b=mask
  if prior is not None and np.linalg.norm(color-prior[idx]['color'])>60:continue
  out.append(dict(label=name,confidence=round(conf,4),box=box,uv=uv,color=color,area=area,id=prior[idx]['id'] if prior is not None else None))
 return out
def flow(old,new,obs):
 if not obs:return [],[]
 points=np.array([o['uv'] for o in obs],np.float32).reshape(-1,1,2)
 arg=dict(winSize=(31,31),maxLevel=2)
 q,ok,_=cv2.calcOpticalFlowPyrLK(old,new,points,None,**arg)
 back,fine,_=cv2.calcOpticalFlowPyrLK(new,old,q,None,**arg)
 boxes=[];keep=[]
 for i,o in enumerate(obs):
  if not ok[i,0] or not fine[i,0] or np.linalg.norm(back[i]-points[i])>1.5:continue
  x,y,w,h=o['box'];dx,dy=np.rint(q[i,0]-points[i,0]).astype(int)
  boxes.append((o['label'],o['confidence'],[x+int(dx),y+int(dy),w,h]));keep.append(o)
 return boxes,keep
def describe(objs,t,refresh):
 nodes=[];edges=[]
 for o in objs:
  nodes.append(dict(id=o['id'],label=o['label'],source='world' if refresh else 'LK',last_detection_score=o['confidence'],center_px=o['uv'].round(1).tolist(),mask_pixels=o['area'],views=o['views'],base_m=o['xyz'].round(5).tolist() if o['xyz'] is not None else None,residual_mm=o.get('residual_mm')))
 for a,b in itertools.combinations(nodes,2):
  if a['base_m'] is None or b['base_m'] is None:continue
  d=np.subtract(a['base_m'],b['base_m'])
  if np.linalg.norm(d)<.16:edges.append([a['id'],'near',b['id']])
  if abs(d[1])>.04:edges.append([a['id'] if d[1]>0 else b['id'],'left_of',b['id'] if d[1]>0 else a['id']])
 return dict(frame=t,units='base_m',nodes=nodes,edges=edges)
