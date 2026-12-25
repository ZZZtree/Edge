from top_check import *
from raw_pose import prepare
from sense3 import RGBBench
for n in range(270,297):
    guard()
    items,bins,i,a=sample(n)
    b=World(items,bins,i)
    try:
        f=RGBBench.capture(b,b.d)
        row=dict(n=n,i=i)
        for mode in ['original','top','priority','adaptive']:
            v=prepare(f,CAT[i][3],True,None,mode)
            o=detect(v,b.seed,.255,True)
            row[mode]=None if not o else [round(float(1000*np.linalg.norm(np.subtract(o['xyz'],b.d.xpos[b.obj]))),2),round(abs((o['yaw']-items[i][2]+90)%180-90),2),o.get('top_weight'),o['flat']]
        print(json.dumps(row),flush=True)
    finally:b.close()
