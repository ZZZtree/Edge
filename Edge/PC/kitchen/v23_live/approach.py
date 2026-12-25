from stack import *
import multiprocessing as mp
def test(cfg):
 k,h=cfg
 r=Kitchen(START)
 r.d.qpos[:]=np.load('v23/cycle2/2-G.npy')[-1]
 r.goal[:]=[.57,.336]
 mj.mj_forward(r.m,r.d)
 for _ in range(50):r.drive()
 a=Place(r,sense(r),(0,1,0))
 a.phases[1]=(245,k,-.19,h,"approach")
 for j in range(2400):
  a.tick()
  if j in (175,244,479,1079,2399):
   print(cfg,j+1,r.xyz(0).round(3),r.touch(0),round(a.drift*1000,2),a.both,flush=True)
  if a.drift>.005:print('drift',cfg,j,r.xyz(0),flush=True);break
 else:print('end',cfg,a.result(),flush=True)
if __name__=='__main__':
 with mp.Pool(6) as p:p.map(test,[(0,.255),(0,.336),(0,.35),(4,.35),(8,.35),(0,.30)])
