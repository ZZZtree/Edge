from free import *
r=Free(c.spec(1))
print("initial",r.xyz(2))
for i in [3,2,0,1]:
 print(i,r.xyz(2),bounds(r,2),flush=True)
 a=c.Pull(r) if i==3 else Transfer(r,i,i)
 for _ in range(2400):a.tick()
 print(a.result(),flush=True)
