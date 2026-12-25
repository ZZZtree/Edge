from stack import *
import multiprocessing as mp
def test(data):
 z,k=data
 r=Kitchen(START)
 r.d.qpos[:]=np.load('v23/cycle1/1-G.npy')[-1]
 r.goal[:]=[-.19,.336]
 mj.mj_forward(r.m,r.d)
 for _ in range(50):r.drive()
 a=Place(r,sense(r),(1,1,3))
 for i in (2,3,4):
  n,l,y,h,p=a.phases[i]
  a.phases[i]=(n,k if i>2 else l,y,.32+z,p)
 for _ in range(1120):a.tick()
 print(z,k,round(a.drift*1000,3),a.both,r.xyz(1).round(3),flush=True)
if __name__=='__main__':
 with mp.Pool(6) as pool:pool.map(test,[(z,k) for k in [20,16,12] for z in [-.008,.0,.014,.025]])
