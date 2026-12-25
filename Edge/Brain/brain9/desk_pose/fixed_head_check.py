from top_check import *
from sense3 import RGBBench
import os
for mode in ('vertical','forward45'):
    guard()
    os.environ['CROWD_HEAD']=mode
    objs,bins,i,a=sample(3)
    b=World({101:objs[101]},bins,101)
    try:
        d=b.d
        for side in 'lr':print(side,d.body(side+'_arm_link0').xpos)
        f=RGBBench.capture(b,d)
        rgb,z,p,rot=f[2]
        print(mode,p,-rot[:,2],b.m.camera('view2').fovy)
        assert np.allclose(p,T+[0,0,.89])
        if mode=='forward45':assert np.allclose(-rot[:,2],np.array([1,0,-1])/np.sqrt(2))
        cv2.imwrite('/tmp/desk_'+mode+'.png',rgb[:,:,::-1])
        b.rend.enable_segmentation_rendering()
        b.rend.update_scene(d,camera='view2')
        seg=b.rend.render()
        b.rend.disable_segmentation_rendering()
        print('target pixels',np.count_nonzero((seg[:,:,1]==int(mj.mjtObj.mjOBJ_GEOM))&np.isin(seg[:,:,0],np.where(b.mask)[0])))
        nvis=0
        for n in range(270,297):
            items,_,i,_=sample(n);x,y,_=items[i]
            q=(T+np.array([x,y,CAT[i][1]/2])/1000-p)@rot
            half=-q[2]*np.tan(np.deg2rad(16))
            nvis+=int(abs(q[1])<half and abs(q[0])<half*4/3)
        print('centers in frustum',nvis)
    finally:b.close()
