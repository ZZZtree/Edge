from shape_rig import Station
from shape_plan import plan
import sys,time
seed=int(sys.argv[1])
k=Station(seed)
goal=sys.argv[2]
raw,ms=plan(goal,k.parts,k.slots)
print(seed,k.parts,k.slots,goal,raw,ms)
done=[]
for t in raw.split(','):
 if t=='STOP':break
 i='ABCD'.index(t[0]);j=int(t[1])-1
 start=time.monotonic()
 result=k.move(i,j)
 ok,off=k.check(i,j)
 print(t,result,ok,off,round(time.monotonic()-start,1))
 if not ok or k.parts[i]!=k.slots[j] or not result[1][0]:break
 done.append((i,j))
print('final',[(i,j,k.check(i,j)) for i,j in done])
