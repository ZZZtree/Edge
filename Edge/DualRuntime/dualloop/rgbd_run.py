"""Vision branch for dual Qt. Simulator state consumed for rendering and post-scoring only."""
from .rgbd_eval import setup
from .rgbd_rig import frames,scan_pose
from .rgbd_local import measure,plan
from .bimanual import ask,compile_plan,execute,adapt,np,time,json,uuid
import cv2

def visual_run(brain,seed,text,base,span,free,angle,novel,notify,yaw=0,roll=0):
    w=setup(seed,novel,span)
    directory=base/uuid.uuid4().hex[:12]
    directory.mkdir(parents=True)
    r=dict(run=directory.name,seed=seed,text=text,angle=angle,yaw=yaw,roll=roll,span=span,novel=novel,
           free=free,ok=False,raw='未执行',infer_s=0)
    t=time.monotonic()
    try:
        scan_pose(w)
        wrists,head=frames(w,[angle],yaw,roll)
        views=[head[angle],*wrists]
        cv2.imwrite(str(directory/'rgb.jpg'),np.hstack([f[0][:,:,::-1] for f in views]))
        r['camera']=[dict(pos=p.tolist(),R=R.tolist(),fovy=f) for _,_,p,R,f in views]
        observed=measure(views)
        r['measure']=observed
        w.path,offset,labels=plan(observed)
        if len(set(labels))<2:raise ValueError('无法区分两个目标')
        obs='左蓝盒右绿罐' if labels[0]=='盒' else '左绿罐右蓝盒'
        r['vision_offset_mm']=offset
        scan_pose(w,True)
        if novel and any(x in text for x in ['蓝','绿','红','黄']):raise ValueError('新几何体模式请按形状指定目标')
        if novel=='compound':text=text.replace('T 块','长块').replace('T块','长块').replace('线轴','圆头棒')
        code,r['infer_s']=ask(brain,obs,text,free=free,geometry=novel)
        r['raw']=code
        steps=compile_plan(obs,code,text.replace('圆头棒','罐').replace('长块','盒'))
        r['dag']=[dict(id=k,arms=h,deps=[steps[i-1][0]] if i else []) for i,(k,_,h) in enumerate(steps)]
        notify(dict(plan=code,dag=r['dag']))
        adapt(w,offset)
        execute(w,steps,directory)
        r['ok']=True
    except (RuntimeError,ValueError) as e:r['error']=str(e)
    r.update(wall_s=round(time.monotonic()-t,3),sim_s=round(w.ticks*w.dt,3),events=w.events,status=w.status())
    np.savez_compressed(directory/'replay.npz',q=np.array(w.snapshots+[w.d.qpos.copy()]))
    (directory/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
    return r
