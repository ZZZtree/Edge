from run import *
from models import row,pair,joblib
h,m,pose=joblib.load(N+'vis.pkl')
score,track,lost=joblib.load(N+'aux.pkl')
headangle=joblib.load(N+"headangle.pkl")
clock=time.perf_counter
def policy(mode,ims):
 if mode=="fast":
  v=[feat(ims[0])];return [*h.predict(v)[0],float(headangle.predict(v)[0])]
 if mode=='base':
  ds=detect(ims[0],True)['blue']
  return [ds[0].x,ds[0].y,0] if len(ds)==1 else None
 if mode=='head':return [*h.predict([feat(ims[0])])[0],0]
 f=features(ims);x,y=m.predict([f])[0]
 if mode=="guard":
  hxy=h.predict([f[:8]])[0];ha=float(headangle.predict([f[:8]])[0])
  if np.linalg.norm(hxy-[x,y])>5 or abs(ha-pose.predict([f])[0])>8:return [*hxy,ha]
  return [x,y,float(pose.predict([f])[0])]
 if mode=='multi':return [x,y,0]
 a=float(pose.predict([f])[0])
 if mode=='pose':return [x,y,a]
 cand=[[x,y,t] for t in [0,a]]
 probs=score.predict_proba([row(x,y,a,*c) for c in cand])[:,1]
 return cand[np.argmax(probs)]
def watchnet(f,frames):
 out=[]
 for k in (1,2):
  if k>=len(frames):continue
  b=clock();v=[pair(f,frames,k)]
  xyz=track.predict(v)[0];p=lost.predict_proba(v)[0,1]
  out.append([k,xyz.tolist(),p,(clock()-b)*1000])
 return out
modes=['base','head','multi','pose','rank']
if __name__=='__main__':
 for i in range(2000+int(sys.argv[1]),2018,3):
  cache={}
  for mode in np.roll(modes,i%5).tolist()+(['fault'] if i<2009 else []):
   y=reset(i);t=clock();ims=rig.snap();b=clock()
   act=policy(mode,ims)
   if mode=='fault':act=[act[0]+(-1)**i*33,act[1],0]
   c=clock()
   key=str(act);reuse=key in cache
   if not reuse:
    frames,r=play(*act) if act else ([], 'no_detection')
    cache[key]=[frames,r,(clock()-c)*1000,mode]
   frames,r,ms,src=cache[key]
   f=features(ims)
   pred=watchnet(f,frames)
   print(json.dumps(dict(seed=i,mode=mode,y=y,f=f,act=act,frames=frames,status=r,source=src,render=(b-t)*1000,decision=(c-b)*1000,physical=ms,pred=pred)))
 rig.rr.close()
