from top_check import *
from raw_pose import prepare
from sense3 import RGBBench
def mount(b,x,y):
    cid=b.m.camera('view2').id
    b.m.cam_pos[cid]=T+[x,y,.89]
    z=np.array([x,y,.89]);z/=np.linalg.norm(z)
    u=np.cross([0,1,0],z);u/=np.linalg.norm(u)
    b.m.cam_quat[cid]=R.from_matrix(np.column_stack([u,np.cross(z,u),z])).as_quat()[[3,0,1,2]]
    mj.mj_forward(b.m,b.d)
if __name__=='__main__':
    b=World({101:[-30,86,2]},sample(3)[1],101)
    for x,y in [(0,0),(.45,0),(-.45,0),(0,.45),(0,-.45)]:
        mount(b,x,y)
        f=RGBBench.capture(b,b.d)
        v=prepare(f,CAT[101][3],True,None,'top')
        print(x,y,detect(v,b.seed,.255,True))
    b.close()
