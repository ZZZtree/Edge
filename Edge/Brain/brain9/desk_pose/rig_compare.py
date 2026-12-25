from crowded import *
import os,cv2
def case(n,rig,execute=False):
    os.environ["CROWD_RIG"]=rig
    objs,bins,i,a=sample(n)
    b=World(objs,bins,i)
    try:
        d=b.d
        f=b.capture(d)
        o=detect(f,b.seed,.255,True)
        r=dict(seed=n,rig=rig,obj=i,action=a,pix=o and o['pixels'],flat=bool(o and o['flat']))
        if o:
            err=1000*(np.array(o['xyz'])-d.xpos[b.obj])
            r.update(err=float(np.linalg.norm(err)),delta=err.round(2).tolist(),yaw=abs((o['yaw']-objs[i][2]+90)%180-90))
        if n==0:
            cv2.imwrite('/tmp/rig_'+rig+'.jpg',np.hstack([v[0] for v in f])[:,:,::-1])
            ids=[b.m.camera("view%d"%j).id for j in range(3)]
            old=d.cam_xpos[ids].copy()
            tmp=copy.copy(d)
            tmp.qpos[[6,33]]+=.25
            mj.mj_forward(b.m,tmp)
            r.update(body=b.m.cam_bodyid[ids].tolist(),motion_mm=(1000*np.linalg.norm(tmp.cam_xpos[ids]-old,axis=1)).round(2).tolist())
        if execute:
            t=run_one(b,a,"new")
            r.update(ok=t['ok'],stage=t['stage'],sec=t['sec'])
        return r
    finally:b.close()
def pair(n):
    return [case(n,rig,n<int(sys.argv[2])) for rig in ('fixed','wrist')]
if __name__=='__main__':
    with ProcessPoolExecutor(int(sys.argv[3])) as pool:
        for res in pool.map(pair,range(int(sys.argv[1]))):
            print(json.dumps(res,ensure_ascii=False,default=float),flush=True)
