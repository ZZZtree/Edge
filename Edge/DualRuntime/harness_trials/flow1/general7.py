from env7 import *
from infer7 import choose
for i in range(8400,8412):
 data=init(i);np.savez(F/f's{i}.npz',**data)
 print(i,flush=True)
