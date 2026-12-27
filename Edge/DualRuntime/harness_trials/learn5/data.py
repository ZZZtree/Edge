from run import *
for i in range(500,900):
 y=reset(i)
 print(json.dumps([i,features(rig.snap()),y]))
rig.rr.close()
