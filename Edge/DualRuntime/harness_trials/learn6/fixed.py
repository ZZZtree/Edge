from policy6 import *
from dualloop import tidy
dual=tidy.Dual
def custom(*args,customize,**kw):
 def change(root):
  customize(root)
  g=root.find(".//body[@name='p00']/geom")
  if group=='box':
   g.set('type','box');g.set('size','.021 .050 .0245');g.set('quat','1 0 0 0')
  if group=='short':g.set('size','.0245 .0375')
  if group=='long':g.set('size','.0245 .065')
 return dual(*args,customize=change,**kw)
tidy.Dual=custom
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
  frames.append([stage,None,w.pos('p00')])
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
for j,group in enumerate(['normal','angle','short','long','box']):
 w=setup(9311,1,span=8,rgb=True);rig=ColorRig(w)
 base=w.d.qpos.copy();idx=w.m.jnt_qposadr[w.m.body_jntadr[w.m.body('p00').id]]
 end=build(w,435,545,0)
 for i in range(int(sys.argv[1]),6,3):
  rng=np.random.default_rng(7000+i)
  x,y=rng.uniform([402,356],[468,414]);a=([-68,-55,-46,48,58,73] if group=='angle' else [-36,-21,-7,11,24,38])[i]
  def reset():
   w.d=mj.MjData(w.m);w.d.qpos[:]=base;w.d.qpos[idx:idx+2]=np.array([x,y])*.001
   w.d.qpos[idx+3:idx+7]=[np.cos(np.radians(a/2)),0,0,np.sin(np.radians(a/2))]
   w.cmd=w.home.copy();w.ticks=0;w.snapshots=[];w.tail=[];w.monitor=None;w.collision=None
   mj.mj_forward(w.m,w.d)
  reset();im=rig.snap()[0];cache={}
  for mode in ['fixed']:
   act=predict(im,mode);act[2]=0;key=tuple(act)
   if key not in cache:
    reset();frames,r=play(*act);cache[key]=[r,mode,[s[2] for s in frames]]
   print(json.dumps([group,i,mode,[x,y,a],act,*cache[key]]))
 rig.rr.close()
