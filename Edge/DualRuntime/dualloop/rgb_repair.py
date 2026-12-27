"""Bounded inline repair nodes, executed by the lease holder before any successor."""
import time
import cv2
import numpy as np
from .color_perception import mask

def confirm(image,initial,ref):
    old=mask(initial,ref.hue)
    boxes=[(x,y,w,h) for x,y,w,h,n in cv2.connectedComponentsWithStats(old)[2][1:]
           if abs(y+h/2-ref.row)<1 and n>900]
    if len(boxes)!=1:return False
    x,y,w,h=boxes[0]
    a=old[y:y+h,x:x+w]
    b=mask(image,ref.hue)[y:y+h,x:x+w]
    coverage=(a&b).sum()/a.sum()
    # Require real boundary evidence on both axes. Reject a filled-in ROI.
    padded=mask(image,ref.hue)[y-4:y+h+4,x-4:x+w+4]
    if padded.shape!=(h+8,w+8):return False
    outside=[padded[:2,4:-4],padded[-2:,4:-4],padded[4:-4,:2],padded[4:-4,-2:]]
    return bool(coverage>.86 and max(side.mean() for side in outside)<.87
                and sum(side.mean()<.32 for side in outside)>=2)

class Repair:
    def __init__(self,mode,record):
        if mode not in ('off','retry','local','full'):raise ValueError(mode)
        self.mode=record['repair_mode']=mode
        self.log=record['repairs']=[]
        self.used=set()
    def insert(self,c,key,reason,steps):
        if self.mode=='off':raise ValueError(reason)
        for name,fn in steps:
            token=(key,name)
            if token in self.used or len(self.used)>=3:continue
            c.check()
            self.used.add(token)
            event=dict(key=key,action=name,reason=reason,parent=c.id,status='aborted')
            self.log.append(event)
            c.emit('repair_insert',key=key,action=name,reason=reason)
            start=time.monotonic()
            try:
                c.phase('repair_'+name)
                result=fn()
                c.check()
                event['status']='verified' if result else 'failed'
                if result:return result
            finally:
                event['cost_ms']=round(1000*(time.monotonic()-start),2)
                c.emit('repair_result',**event)
            if self.mode=='retry':break
        raise ValueError(reason)

def landing(image,key):
    # Gross landing evidence only, never a 3-D success score.
    m=mask(image,'orange')
    if key=='t0':
        return bool(m[310:370,325:485].sum()>700 and m[399:450,260:550].sum()<400)
    return bool(m[245:305,505:635].sum()>700)
