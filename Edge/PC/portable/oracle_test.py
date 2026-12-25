"""Diagnostic control: replace initial observation only. Later vision guards stay active."""
import crowded as cr
from crowded import *
def control(n):
 objects,bins,i,a=sample(n)
 b=World(objects,bins,i)
 detector=cr.detect
 try:
  obs=detector(b.capture(b.d),b.seed,.255,True)
  _,w,l,_=CAT[i]
  def exact(*args):
   axis=b.d.xmat[b.obj].reshape(3,3)[:,0]
   yaw=np.degrees(np.arctan2(axis[1],axis[0]))%180-90
   return dict(obs or {},xyz=b.origin.tolist(),width=w,length=l,yaw=float(yaw),flat=True,size_mm=[w,l,w])
  cr.detect=exact
  return dict(seed=n,target=i,action=a,exact=exact(),result=run_one(b,a,'new'))
 finally:
  cr.detect=detector;b.close()
if __name__=='__main__':
 with ProcessPoolExecutor(6) as p:
  for r in p.map(control,range(27)):print(json.dumps(r,ensure_ascii=False,default=float),flush=True)
