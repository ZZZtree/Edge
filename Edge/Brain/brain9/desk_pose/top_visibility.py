from top_check import *
from raw_pose import segment
from sense3 import RGBBench
# Offline diagnostic labels only, never used by the runtime.
for n in [3]+list(range(270,297)):
    guard()
    items,bins,i,a=sample(n)
    b=World({i:items[i]} if n==3 else items,bins,i)
    try:
        frame=RGBBench.capture(b,b.d)[2]
        mask=segment(frame,CAT[i][3],True)>0
        rr=b.rend
        rr.enable_segmentation_rendering()
        rr.update_scene(b.d,camera="view2")
        seg=rr.render()
        rr.disable_segmentation_rendering()
        target=(seg[:,:,1]==int(mj.mjtObj.mjOBJ_GEOM))&np.isin(seg[:,:,0],np.where(b.mask)[0])
        print(json.dumps(dict(n=n,visible=int(target.sum()),selected=int(mask.sum()),matched=int((target&mask).sum()))),flush=True)
    finally:b.close()
