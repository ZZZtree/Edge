import numpy as np,cv2,sys,time,os,json
from types import SimpleNamespace
from dualloop.tidy import setup,mj
from dualloop.rgb_camera import ColorRig
from dualloop.rgb_actions import Player,build,fit,target
from dualloop.color_perception import mask,detect
cv2.setNumThreads(1)
N=os.environ['N']+'/'
def feat(im):
 z=mask(im,'blue')
 cc,labels,stats,cent=cv2.connectedComponentsWithStats(z)
 if cc<2:return [0]*8
 k=1+stats[1:,4].argmax()
 u,v,b,h,s=stats[k];p,q=cent[k]
 m=cv2.moments((labels[v:v+h,u:u+b]==k).astype('uint8'))
 return [p,q,int(b),int(h),int(s)]+[m[j]/s for j in ('mu20','mu02','mu11')]
from models import row,joblib
N=os.environ['L']+'/'
h=joblib.load(N+'vis.pkl')[0];yaw=joblib.load(N+'headangle.pkl');score=joblib.load(N+'aux.pkl')[0]
def predict(im,mode):
 v=[feat(im)];x,y=h.predict(v)[0];a=float(yaw.predict(v)[0])
 if mode=='rated':
  ts=[0,a];p=score.predict_proba([row(x,y,a,x,y,t) for t in ts])[:,1]
  return [x,y,ts[np.argmax(p)]]
 return [x,y,a]
def path(w,x,y,a):
 q=np.array([-.87,-1.55,1.22,-1.79,.27,.01,.57]);rows=[]
 for z in range(0,151,10):
  e,q=fit(w,target(w,1570,x,y,-210.55+z,0,32+a),q)
  if e>.45:raise RuntimeError('ik')
  rows.append(q)
 return np.array(rows)
