"""RGB only. Fixed calibrated camera and table plane, horizontal cylinders."""
import numpy as np,cv2
from dataclasses import dataclass
F=300/np.tan(np.deg2rad(34.5))
@dataclass(frozen=True)
class Detection:
    hue:str
    x:float
    y:float
    length:float
    diameter:float
    row:float

def mask(im,k):
    if im.dtype!=np.uint8 or im.shape!=(600,960,3):raise ValueError('expected RGB8 960x600')
    h,s,v=cv2.split(cv2.cvtColor(im,cv2.COLOR_RGB2HSV))
    a,b,m={'blue':(94,115,132),'green':(57,82,132),'orange':(7,28,188)}[k]
    return ((h>=a)&(h<=b)&(s>=m)&(v>48)).astype(np.uint8)
def detect(im,partial=False,columns=2):
    items={}
    for k in ('blue','green','orange'):
        candidates=[]
        for u,v,w,h,area in cv2.connectedComponentsWithStats(mask(im,k))[2][1:]:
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
