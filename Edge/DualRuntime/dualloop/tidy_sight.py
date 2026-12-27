"""Controller: images and fixed optical calibration only."""
import numpy as np
import cv2
class TidySight:
    def __init__(self,x,sign):
        self.x=x;self.sign=sign
        self.open=None
    def read(self,views):
        rgb,z=views[0]
        h,w=z.shape
        hsv=cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV)
        mask=cv2.inRange(hsv,(6,130,45),(22,255,255))
        y,x=np.nonzero((mask>0)&(z>.22)&(z<1.15))
        f=h*.5/np.tan(np.deg2rad(34.5))
        dep=z[y,x]*1000
        u=(x-(w-1)/2)*dep/f
        v=((h-1)/2-y)*dep/f
        # 45 degrees down, forward along robot X; head fixed in base.
        X=25.43+(dep+v)*.70710678
        Y=(-.1-u)*self.sign
        Z=292.04+(v-dep)*.70710678
        inside=(abs(X-self.x)<72)&(Z>-228)&(Z<20)&(abs(Y)<300)
        pts=np.c_[X,Y,Z][inside]
        out=dict(pixels=len(pts))
        if len(pts)>30:
            out['xyz']=np.round(np.percentile(pts,[5,50,95],axis=0),1).tolist()
            mid=pts[np.abs(pts[:,1])<38]
            if len(mid)>60:out['top']=round(float(np.percentile(mid[:,2],88)),2)
            for name,low,high in [('middle',-50,55),('right',-170,-55),('left',55,170)]:
                b=pts[(pts[:,1]>low)&(pts[:,1]<high)]
                if len(b)>12:out[name]=round(float(np.percentile(b[:,2],85)),1)
        if self.open is not None:
            for k,side in enumerate(['head','lw','rw']):
                old=self.open[k][1]
                cur=views[k][1]
                ok=(old>.025)&(cur>.025)
                out[side]=int(np.sum((np.abs(old-cur)>.012)&ok))
        return out
