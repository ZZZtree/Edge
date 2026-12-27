"""Retarget the wrist in world coordinates, retaining demonstration orientation."""
from .dual_world import Dual,np,mj
from .bimanual_plan import ROOT
DATA=ROOT/'dual_data'

def adapt(w,offsets,turns=None):
    from scipy.spatial.transform import Rotation
    m=w.m
    d=mj.MjData(m)
    path=w.path.copy()
    for j in range(2):
        bid=m.body('lr'[j]+'_arm_link7').id
        sl=slice(j*27,j*27+7)
        dof=m.jnt_dofadr[m.body_jntadr[bid]]
        jac=np.empty((6,m.nv))
        times=np.unique(np.r_[np.arange(0,len(w.stages),40),len(w.stages)-1])
        corrections=[]
        for t in times:
            d.qpos[:54]=w.path[:,t].ravel()
            mj.mj_kinematics(m,d)
            a=min(1,t/1150)
            target=d.xpos[bid].copy()+np.r_[offsets[j],0]*0.001*a*a*(3-2*a)
            q=d.xquat[bid].copy()
            if turns is not None:
                pivot=np.r_[np.array(offsets[j])*0.001,0.]
                # Rotation around the demonstrated grasp anchor in base coordinates.
                center=np.r_[turns[j][1],0.]/1000
                rot=Rotation.from_euler('z',turns[j][0]*a*a*(3-2*a),degrees=True)
                target+=rot.apply(d.xpos[bid]-center)-(d.xpos[bid]-center)
                q=(rot*Rotation.from_quat(q[[1,2,3,0]])).as_quat()[[3,0,1,2]]
            err=np.zeros(6)
            for _ in range(8):
                mj.mj_kinematics(m,d)
                mj.mj_comPos(m,d)
                err[:3]=target-d.xpos[bid]
                mj.mju_subQuat(err[3:],q,d.xquat[bid])
                err[3:]=d.xmat[bid].reshape(3,3)@err[3:]
                if np.linalg.norm(err)<1e-5:break
                mj.mj_jacBody(m,d,jac[:3],jac[3:],bid)
                J=jac[:,dof-6:dof+1]
                d.qpos[sl]+=J.T@np.linalg.solve(J@J.T+np.eye(6)*1e-5,err)
            if np.linalg.norm(err)>.001: raise RuntimeError('ik_residual')
            corrections.append(d.qpos[sl]-w.path[j,t,:7])
        for k,v in enumerate(np.array(corrections).T):
            path[j,:,k]+=np.interp(np.arange(len(w.stages)),times,v)
        r=m.jnt_range[sl]
        if np.any(abs(np.diff(path[j,:,:7],axis=0))>.05):raise RuntimeError('discontinuous')
        if ((path[j,:,:7]<r[:,0])|(path[j,:,:7]>r[:,1])).any(): raise RuntimeError('limit')
    w.path_cmd=path

def make(kind,seed,span=30):
    rng=np.random.default_rng(seed)
    pair=kind=='pair'
    if pair:
        left,right=map(int,rng.permutation([5,103]))
        w=Dual(DATA,right,left=left)
        names=['蓝盒' if k==5 else '绿罐' for k in (left,right)]
        offset=rng.integers(-span,span+1,(2,2)).tolist()
        obs='左'+names[0]+'右'+names[1]
    else:
        if kind not in ('drawer','bar'):raise ValueError(kind)
        w=Dual(DATA,103,'drawer' if kind=='drawer' else True)
        obs='左抽屉右绿罐' if w.drawer else '双把手杆'
        offset=[0,0]
    w.reset(offset)
    for g,name in enumerate(w.geoms):
        if name=='table':w.m.geom_rgba[g]=[.35,.40,.44,1]
        if name in ('left_item','object') and not(w.drawer and name=='left_item'):
            w.m.geom_rgba[g]=[.98,.43,.12,1] if w.joined else ([.06,.39,.86,1] if pair and names[int(name=='object')]=='蓝盒' else [.03,.68,.28,1])
    return w,obs,offset

if __name__=='__main__':
    from .dual_tasks import grasp
    for n in range(4):
        w,o,s=make('pair',n)
        print(n,o,s,w.d.xpos[w.body],w.m.jnt_range[:7])
        try:
            adapt(w,s)
            grasp(w,'both')
        except RuntimeError as e:print(e)
        print(w.status())
