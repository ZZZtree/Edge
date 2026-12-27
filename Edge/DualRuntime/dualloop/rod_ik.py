from .rod import *
from scipy.optimize import least_squares
def target(w,t,x,y,z,roll=0,yaw=32,j=0):
    m=w.m;d=mj.MjData(m)
    d.qpos[:54]=w.path[:,t].ravel()
    mj.mj_kinematics(m,d)
    bid=m.body('lr'[j]+'_arm_link7').id
    sign=1-2*j
    rot=Rot.from_euler('y',roll,degrees=True)*Rot.from_euler('z',sign*yaw,degrees=True)
    v=rot.apply(d.xpos[bid]-[.435,.321*sign,-.21055])+np.array([x,y*sign,z])*.001
    return v,(rot*Rot.from_quat(d.xquat[bid][[1,2,3,0]])).as_matrix()

def fit(w,goal,start,j=0):
    m=w.m;d=mj.MjData(m)
    sl=slice(j*27,j*27+7)
    bid=m.body('lr'[j]+'_arm_link7').id
    v,R=goal
    def err(q):
        d.qpos[sl]=q
        mj.mj_kinematics(m,d)
        mat=np.empty(9);mj.mju_quat2Mat(mat,d.xquat[bid])
        return np.r_[d.xpos[bid]-v,(mat-R.ravel())*.12,(q-start)*.0008]
    lo,hi=m.jnt_range[sl].T
    res=least_squares(err,np.clip(start,lo,hi),bounds=(lo,hi),max_nfev=60,gtol=1e-9)
    return np.linalg.norm(err(res.x)[:12])*1000,res.x

if __name__=='__main__':
    w=scene()
    for y in [150,200,250]:
        for roll in [-45,-30,-15,0,15,30,45]:
            q=w.path[0,1570,:7]
            a,q=fit(w,target(w,1570,435,y,-210,roll),q)
            b,p=fit(w,target(w,1570,435,y,-110,roll),q)
            print(y,roll,round(a,2),round(b,2),q.round(2))
