"""Visual tabletop check and bounded correction. Simulation only."""
import numpy as np
import cv2
from .rod_trial import target,fit,require

def tabletop(frame,x_goal):
    rgb,d=frame
    mask=cv2.inRange(cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV),(6,130,45),(22,255,255))
    h,w=d.shape
    y,x=np.nonzero(mask)
    z=d[y,x]*1000
    f=h*.5/np.tan(np.deg2rad(34.5))
    v=((h-1)/2-y)*z/f
    X=25.43+(z+v)*.70710678
    Y=-.1-(x-(w-1)/2)*z/f
    Z=292.04+(v-z)*.70710678
    ok=(abs(X-x_goal)<88)&(Z>-225)&(Z<-172)&(abs(Y)<290)
    if ok.sum()<200:return None
    return [round(float(np.median(X[ok])+7),1),round(float(np.mean(np.percentile(Y[ok],[3,97]))),1)]

def recenter(w,hist,x,y):
    error=hist['carry']['xyz'][1][0]-hist['table']['xyz'][1][0]
    dx=float(np.clip(-error,-48,48))
    # Bound the inward shift to keep the descent away from the near workspace edge.
    dx=max(dx,380-x)
    q=w.cmd[1,:7].copy()
    for s in np.linspace(0,1,7)[1:]:
        e,p=fit(w,target(w,1570,x+dx*s,y+60,-90.55,j=1),q,1)
        require(e<.45 and np.max(abs(p-q))<.25,'recenter_ik')
        for t in np.linspace(0,1,46)[1:]:
            w.cmd[1,:7]=q+(p-q)*t
            w.step()
        q=p
    return x+dx

def lower_path(w,x,y):
    from .rod_trial import build
    try:return build(w,x,y,0),26
    except RuntimeError:
        # Only solve for heights used between carry, release and withdrawal.
        q=np.array([-.87,-1.55,1.22,-1.79,.27,.01,.57])
        rows=[]
        for z in range(150,19,-10):
            e,p=fit(w,target(w,1570,x,y,-210.55+z),q)
            if e>.45:break
            rows.append(p)
            q=p
        if len(rows)<11:raise
        floor=16-len(rows)
        return np.array([q]*floor+rows[::-1]),max(26,10*floor)
