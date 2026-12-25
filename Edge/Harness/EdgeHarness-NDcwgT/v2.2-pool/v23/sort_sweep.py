from stack import *
import multiprocessing as mp
def test(n):
 a=Place(r,sense(r),(2,1,2))
 for i in (7,8,9):
  t,*v=a.phases[i]
  a.phases[i]=(t-n,*v)
 for j in range(2400):a.tick()
 print(n,a.result(),flush=True)
if __name__=='__main__':
 r=Mixed(START)
 for _ in range(80):r.drive()
 a=Place(r,sense(r),(0,2,0))
 for _ in range(2400):a.tick()
 assert a.result()['ok']
 with mp.get_context('fork').Pool(6) as pool:pool.map(test,[20,40,60,80,100,120])
