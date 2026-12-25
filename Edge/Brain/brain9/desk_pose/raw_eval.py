from crowded import *
from raw_pose import prepare
import os
def case(n):
    objects,bins,i,a=sample(n)
    b=World(objects,bins,i)
    try:
        r=dict(n=n,i=i,a=a)
        for mode in ['marked','raw']:
            b.vision=mode
            f=b.capture(b.d)
            o=detect(f,b.seed,.255,True)
            if o:
                err=(np.array(o['xyz'])-b.d.xpos[b.obj])*1000
                r[mode]=[round(np.linalg.norm(err),2),round(abs((o['yaw']-objects[i][2]+90)%180-90),2),o['flat'],o['pixels'],err.round(1).tolist()]
        return r
    finally:b.close()
if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        for r in pool.map(case,range(int(sys.argv[1]),int(sys.argv[2]))):print(json.dumps(r,ensure_ascii=False,default=float),flush=True)
