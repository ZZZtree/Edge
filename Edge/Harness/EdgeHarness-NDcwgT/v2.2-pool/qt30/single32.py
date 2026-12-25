from cleanup_view import *
import sys
r=Room(spec(0))
pull=sys.argv[1]=='pull'
i=3 if pull else 1
a=Pull(r) if pull else Carry(r,i,r.xyz(i)[1],0)
side=sys.argv[2]
r.path=r.path.copy()
j=7 if side=='l' else 0
r.path[:,j:j+7]=r.path[0,j:j+7]
seen=set()
for t in range(2400 if pull else 1080):
 a.tick()
 seen.update(r.touch(i))
 if t in (779,1079,1599,2399):print(t,r.touch(i),seen,r.xyz(i),r.opening)
print(a.result() if pull else a.min_z)
