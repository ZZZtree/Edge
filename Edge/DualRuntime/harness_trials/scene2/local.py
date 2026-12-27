from graph import *
def local(old,new,obs):
 boxes=[];keep=[]
 for o in obs:
  x,y,w,h=o['box']
  if x<0 or y<0 or x+w>960 or y+h>600:continue
  patch=old[y:y+h,x:x+w]
  a,b=max(x-18,0),max(y-18,0)
  score=cv2.matchTemplate(new[b:y+h+18,a:x+w+18],patch,cv2.TM_CCOEFF_NORMED)
  _,v,_,(u,t)=cv2.minMaxLoc(score)
  if v<.78:continue
  boxes.append((o['label'],o['confidence'],[a+u,b+t,w,h]));keep.append(o)
 return boxes,keep
