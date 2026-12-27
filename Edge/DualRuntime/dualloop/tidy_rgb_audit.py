"""Offline camera coverage only. No depth, no object pose supplied to motion."""
from .tidy import setup,DATA,mj,np,json
from .sight_probe import Rig
def audit(seed,span):
    w=setup(seed,2,span=span)
    rig=Rig(w);m=w.m
    mj.mj_forward(m,w.d)
    out={}
    try:
        for mode in ('original','common'):
            if mode=='common':
                q=np.load(DATA/'103.npz')['home']
                left=q.copy();left[[0,2,4,6]]*=-1
                w.d.qpos[:54]=np.r_[left,q]
                mj.mj_forward(m,w.d)
            out[mode]={}
            for name in ('view2','wrist_cam_left','wrist_cam_right'):
                rig.rr.update_scene(w.d,camera=name)
                rgb=rig.rr.render()
                h,width,_=rgb.shape
                a,b=rig.rr.scene.camera
                origin=(a.pos+b.pos)*.5
                fwd=a.forward;up=a.up;right=np.cross(fwd,up)
                visible=[]
                for k in w.items:
                    # Ground truth used only to score projection into the frustum. No occlusion test.
                    p=w.d.body('object' if k=='t0' else k).xpos-origin
                    z=p@fwd
                    if z<=0:continue
                    u=(p@right)*a.frustum_near/z
                    v=(p@up)*a.frustum_near/z
                    if a.frustum_bottom<v<a.frustum_top and abs(u-a.frustum_center)<(a.frustum_top-a.frustum_bottom)*width/h/2:
                        visible.append(k)
                out[mode][name]=visible
    finally:rig.rr.close()
    return out
if __name__=='__main__':
    results={s:audit(s,a) for s,a in [(42,15),(87,25),(204,15)]}
    print(results)
    (DATA/'shuffle1'/'rgb_coverage.json').write_text(json.dumps(results))
