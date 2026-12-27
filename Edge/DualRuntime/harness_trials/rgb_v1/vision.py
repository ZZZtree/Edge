import numpy as np,cv2
from dualloop.color_perception import Detection,F
bounds={'blue':(94,115,132),'green':(57,82,132),'orange':(7,28,188)}
def single(hsv,k):
    a,b,m=bounds[k]
    return cv2.inRange(hsv,(a,m,49),(b,255,255))
def detect(im,partial=False,columns=2):
    if im.dtype!=np.uint8 or im.shape!=(600,960,3):raise ValueError('expected RGB8 960x600')
    # A valid component starts below row 205 and ends before 472.
    # Components extending below the crop fail the height or row test.
    hsv=cv2.cvtColor(im[204:475],cv2.COLOR_RGB2HSV)
    items={}
    for k in bounds:
        candidates=[]
        for u,v,w,h,area in cv2.connectedComponentsWithStats(single(hsv,k))[2][1:]:
            v=int(v)+204
            if not (area>900 and 205<v<420 and 17<h<53 and 48<w<330 and w>1.4*h):continue
            a,b=np.arctan((np.array([v,v+h])-300)/F)+np.pi/4
            m=(a+b)/2
            d=527.04/(np.sin(m)+np.sin((b-a)/2))
            radius=d*np.sin((b-a)/2)
            x=25.43+d*np.cos(m)
            D=d*np.cos(m-np.pi/4)
            hi=((480-u)*D-abs(480-u)*radius)/F
            lo=((480-u-w)*D+abs(480-u-w)*radius)/F
            y=(hi+lo)*.5-.1
            if not (26<2*radius<72 and 50<hi-lo<470):continue
            candidates.append(Detection(k,*map(float,[x,y,hi-lo,radius*2,v+h/2])))
        if partial:
            items[k]=candidates
            continue
        if len(candidates)!=(2 if k=='orange' else columns):raise ValueError(k+'_count_'+str(len(candidates)))
        for i,item in enumerate(sorted(candidates,key=lambda c:c.x)):
            items['t'+str(i) if k=='orange' else 'p'+str(i)+str(int(k=='green'))]=item
    return items

def project(camera,xyz):
    x,y,z=(np.asarray(xyz)*.001-camera[:3])@camera[3:12].reshape(3,3)
    if z>=-.01:return None
    f=300/np.tan(np.deg2rad(camera[-1]/2))
    return (480-f*x/z,300+f*y/z)
def evidence(obs,views,cams):
    # Only for resting horizontal objects. Never infer identity from color alone.
    out=[]
    for k,objects in obs.items():
        for o in objects:
            votes=[]
            for im,cam in zip(views[1:],cams[1:]):
                p=project(cam,(o.x,o.y,-235+o.diameter/2))
                if p is None or not (7<=p[0]<953 and 7<=p[1]<593):continue
                u,v=map(round,p)
                hsv=cv2.cvtColor(im[v-6:v+7,u-6:u+7],cv2.COLOR_RGB2HSV)
                votes.append(cv2.countNonZero(single(hsv,k))>=85)
            out.append((o,any(votes)))
    return out
