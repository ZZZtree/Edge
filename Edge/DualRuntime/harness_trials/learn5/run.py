import numpy as np,cv2,sys,time,os,json
from types import SimpleNamespace
from dualloop.tidy import setup,mj
from dualloop.rgb_camera import ColorRig
from dualloop.rgb_actions import Player,build,fit,target
from dualloop.color_perception import mask,detect
cv2.setNumThreads(1)
N=os.environ['N']+'/'
w=setup(9311,1,span=8,rgb=True,stations=(435,550,650,750) if os.getenv('CROWDED') else None)
rig=ColorRig(w)
base=w.d.qpos.copy()
idx=w.m.jnt_qposadr[w.m.body_jntadr[w.m.body('p00').id]]
end=build(w,435,545,0)
def reset(i):
 rng=np.random.default_rng(i)
 x,y,a=rng.uniform([402,356,-42],[468,414,42])
 w.d=mj.MjData(w.m);w.d.qpos[:]=base
 w.d.qpos[idx:idx+2]=[x*.001,y*.001]
 w.d.qpos[idx+3:idx+7]=[np.cos(np.radians(a/2)),0,0,np.sin(np.radians(a/2))]
 w.cmd=w.home.copy();w.ticks=0;w.snapshots=[];w.tail=[];w.monitor=None;w.collision=None
 mj.mj_forward(w.m,w.d)
 return [x,y,a]
def feat(im):
 z=mask(im,'blue')
 cc,labels,stats,cent=cv2.connectedComponentsWithStats(z)
 if cc<2:return [0]*8
 k=1+stats[1:,4].argmax()
 u,v,b,h,s=stats[k];p,q=cent[k]
 m=cv2.moments((labels[v:v+h,u:u+b]==k).astype('uint8'))
 return [p,q,int(b),int(h),int(s)]+[m[j]/s for j in ('mu20','mu02','mu11')]
def features(ims):return sum(map(feat,ims),[])
def play(x,y,a):
 q=np.array([-.87,-1.55,1.22,-1.79,.27,.01,.57]);rows=[]
 for z in range(0,151,10):
  e,q=fit(w,target(w,1570,x,y,-210.55+z,0,32+a),q)
  if e>.45:return [],'ik'
  rows.append(q)
 frames=[]
 def send(q):
  w.cmd[:]=q;w.step()
 def watch(stage):
  frames.append([stage,features(rig.snap()),w.pos('p00')])
 p=Player(w,w.home,send,False);p.control=SimpleNamespace(check=lambda:None)
 try:p.pair({'p00':(0,np.array(rows),end,0)},watch)
 except (ValueError,RuntimeError) as e:return frames,str(e)
 before=w.pos('p00')
 for _ in range(150):w.step()
 names=[]
 for c in w.d.contact:
  bs=[w.m.body(w.m.geom_bodyid[g]).name for g in c.geom]
  if 'p00' in bs:names+=bs
 ok=frames[1][2][2]>-160 and np.linalg.norm(np.subtract(w.pos('p00')[:2],[435,545]))<45 and np.linalg.norm(np.subtract(before,w.pos('p00')))<3 and 'table' in names and not any(n.startswith(('l_','r_')) for n in names)
 return frames,'ok' if ok else 'miss'+str(names[:6])
if __name__=='__main__':
 for i in range(3):
  t=time.time();x,y,a=reset(i);ims=rig.snap();print(x,y,a,features(ims),detect(ims[0],True)['blue'])
  f,r=play(x,y,[0,a,0][i]);print(r,[k[2] for k in f],time.time()-t)
 rig.rr.close()
