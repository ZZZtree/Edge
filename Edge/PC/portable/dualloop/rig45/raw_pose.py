import cv2,numpy as np
from whole_v2 import T
class Views(list):
    pass

def segment(frame,color,initial,prior=None):
    rgb,z,pos,R,*intr=frame
    hue,sat,val=cv2.split(cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV))
    ref=cv2.cvtColor(np.array([[list(bytes.fromhex(color[1:]))]],np.uint8),cv2.COLOR_RGB2HSV)[0,0,0]
    dist=abs((hue.astype(int)-int(ref)+90)%180-90)
    y,x=np.where((dist<=8)&(sat>85)&(val>40)&(z>.10)&(z<1.8))
    f=150/np.tan(np.deg2rad(intr[0]/2 if intr else 16))
    p=np.c_[(x-199.5)/f,(149.5-y)/f,-np.ones(len(y))]*z[y,x,None]@R.T+pos-T
    # Static pickup workspace; no simulator segmentation IDs or target coordinates.
    keep=(p[:,2]>.001)&(p[:,2]<(.065 if initial else .23))&(abs(p[:,1])<.255)&(p[:,0]>-.26)&((p[:,0]<.022)|(p[:,2]>.044))
    if prior is not None:
        keep &= np.linalg.norm(p-np.subtract(prior,T),axis=1)<.090
    m=np.zeros_like(hue);m[y[keep],x[keep]]=255
    _,labels,stats,_=cv2.connectedComponentsWithStats(m)
    if len(stats)>1:m=(labels==1+stats[1:,4].argmax()).astype(np.uint8)*255
    return m

def prepare(frames,color,initial,prior=None,policy="original"):
    out=Views(frames)
    out.masks=[segment(f,color,initial,prior) for f in frames]
    out.policy=policy
    if policy=="top":
        out.masks[:2]=[np.zeros_like(m) for m in out.masks[:2]]
        return out
    return consensus(out)

def consensus(out):
    centers=[]
    for f,m in zip(out,out.masks):
        _,z,pos,R,*intr=f
        y,x=np.where(m)
        focal=150/np.tan(np.deg2rad(intr[0]/2 if intr else 16))
        pts=np.c_[(x-199.5)/focal,(149.5-y)/focal,-np.ones(len(y))]*z[y,x,None]@R.T+pos
        centers.append(np.median(pts,axis=0) if len(y)>20 else np.full(3,np.nan))
    c=np.array(centers)
    agree=np.linalg.norm(c[:,None]-c,axis=-1)<.075
    # Prefer consensus, then close view with the most foreground pixels.
    best=max(range(3),key=lambda j:(agree[j].sum(),np.count_nonzero(out.masks[j])))
    if out.policy=="priority" and np.count_nonzero(out.masks[2])>=100:
        best=2
    for j in range(3):
        if not agree[best,j]:out.masks[j].fill(0)
    return out

def top_center(cloud,ids,default,x_limit,adaptive=False):
    spans={}
    centers={}
    for j,p in zip(ids,cloud):
        q=p-T
        a=p[(q[:,2]>.001)&(q[:,2]<.32)&(abs(q[:,0])<x_limit)&(abs(q[:,1])<.16)]
        if len(a)>=50:
            bounds=np.percentile(a,[2,98],axis=0)
            centers[j]=bounds.mean(0)
            spans[j]=np.linalg.norm((bounds[1]-bounds[0])[:2])
    if 2 not in centers:return default,0.
    if adaptive and spans[2]<.72*max(spans.values()):return default,0.
    top=centers.pop(2)
    wrists=[v for v in centers.values() if np.linalg.norm(v-top)<.035]
    if not wrists:return top,1.
    return .8*top+.2*np.mean(wrists,axis=0),.8
