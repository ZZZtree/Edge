from graph import *
def project(cam,p):
 q=(p-cam[:3])@cam[3:12].reshape(3,3)
 if q[2]>=0:return None
 return np.rint(q[:2]/(-q[2])*[1,-1]*300/np.tan(np.deg2rad(cam[-1]/2))+[480,300]).astype(int)
def guided(cams,views,sets):
 # Calibrated tabletop, initial search altitude midpoint of a 0–80 mm slab.
 candidates=[];taken=[[],[],[]]
 for o in sets[0]:
  d=ray(cams[0],o['uv'])
  if d[2]>=-.1:continue
  seed=cams[0,:3]+(-.235+.04-cams[0,2])/d[2]*d
  if not (.2<seed[0]<.82 and abs(seed[1])<.63):continue
  candidates.append(o)
  for j in [1,2]:
   p=project(cams[j],seed)
   if p is None or not (0<=p[0]<960 and 0<=p[1]<600):continue
   x,y=p;a=max(x-100,0);b=max(y-100,0)
   patch=views[j][b:y+101,a:x+101]
   # Chromaticity distance to detected instance, independent of prompt color.
   c=o['color'].astype(np.float32)
   chroma=c/(c.sum()+1)
   lo=np.maximum(0,chroma-.10);hi=chroma+.10
   v=patch.astype(np.float32)
   q=v/(cv2.transform(v,np.ones((1,3),np.float32))[:,:,None]+1)
   m=cv2.inRange(q,tuple(map(float,lo)),tuple(map(float,hi)))
   n,l,s,cent=cv2.connectedComponentsWithStats(m)
   opts=[]
   for k in range(1,n):
    if s[k,4]<80:continue
    uv=cent[k]+[a,b]
    if np.linalg.norm(uv-p)>45:continue
    w=dict(uv=uv,color=c)
    t=intersect(cams,[(0,o),(j,w)])
    if t is None:continue
    xyz,err=t
    if not (-.24<xyz[2]<-.135 and err<.012):continue
    opts.append((err+.0002*np.linalg.norm(uv-p),k,w))
   if opts:
    w=min(opts)[2]
    if not any(np.linalg.norm(u-w['uv'])<6 for u in taken[j]):
     sets[j].append(w);taken[j].append(w['uv'])
 return fuse(cams,[candidates,*sets[1:]])
