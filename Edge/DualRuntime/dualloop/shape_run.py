"""Two unlabeled tabletop objects. Qwen selects arms/order, geometry selects the grip."""
from .shape_scene import create
from .shape_depth import propose
from .shape_test import motion
from .rgbd_rig import scan_pose,frames
from .bimanual import arm_batch,execute
import re,time,json,uuid,numpy as np,cv2

def dispatch(brain,text,obs):
    desc='，'.join(s+'侧长宽高毫米'+str(np.round(o['size']).astype(int).tolist()) for s,o in zip('左右',obs))
    raw=brain(dict(system='两个未命名物体，各用同侧手操作。只支持提起。按机器人左右分配。两件都拿时输出双，先后执行输出左右或右左。仅一件时输出左或右。不明确、否定或不支持则停。',
        text=desc+'。请求：'+text,grammar='root ::= "左" | "右" | "双" | "左右" | "右左" | "停"')).strip()
    if raw=='停' or re.search('不|别|取消|停止|扔|放|交接',text) or not re.search('抓|提|拿|抬|举',text):
        raise ValueError('未确认提起指令')
    if re.search('同时|两件|两个|一起|都',text) and not re.search('先|再',text) and raw!='双':
        raise ValueError('双手指令不一致')
    if ('左' in text)!=('右' in text) and raw!=('左' if '左' in text else '右'):
        raise ValueError('手侧冲突')
    if re.search('先|再',text) and (len(raw)!=2 or text.find(raw[0])>text.find(raw[1])):
        raise ValueError('顺序冲突')
    return raw,[arm_batch(['左','右'],[0,1])] if raw=='双' else [arm_batch([s],['左右'.index(s)]) for s in raw]

def run_shape(brain,seed,text,base,span,angle,notify,yaw,roll):
    w,_=create(seed,span)
    directory=base/uuid.uuid4().hex[:12]
    directory.mkdir(parents=True)
    r=dict(run=directory.name,seed=seed,text=text,angle=angle,yaw=yaw,roll=roll,span=span,
           ok=False,raw='未执行',infer_s=0,mode='geometry')
    t=time.monotonic()
    try:
        scan_pose(w)
        wrists,heads=frames(w,[angle],yaw,roll)
        views=[heads[angle],*wrists]
        cv2.imwrite(str(directory/'rgb.jpg'),np.hstack([f[0][:,:,::-1] for f in views]))
        r['objects']=obs=propose(views)
        scan_pose(w,True)
        start=time.monotonic()
        r['raw'],steps=dispatch(brain,text,obs)
        r['infer_s']=round(time.monotonic()-start,3)
        r['dag']=[dict(id=k,arms=h,deps=[steps[i-1][0]] if i else []) for i,(k,_,h) in enumerate(steps)]
        notify(dict(plan=r['raw'],dag=r['dag']))
        from .shape_preview import preview
        r['attempts']=[]
        r['turns']=preview(w,obs,steps,directory,r['attempts'])
        execute(w,steps,directory)
        r['ok']=True
    except (RuntimeError,ValueError) as e:r['error']=str(e)
    r.update(wall_s=round(time.monotonic()-t,3),sim_s=round(w.ticks*w.dt,3),events=w.events,status=w.status())
    np.savez_compressed(directory/'replay.npz',q=np.array(w.snapshots+[w.d.qpos.copy()]))
    (directory/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
    return r
