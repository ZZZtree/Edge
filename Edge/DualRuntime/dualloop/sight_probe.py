from .rod_handoff import *
from .dual_offset import mj
from .sight import Sight
import cv2
class Rig:
    def __init__(self,w):
        self.w=w;m=w.m
        cam=m.camera('view2')
        cam.pos[:]=[.02543,-.0001,.29204]
        m.cam_orthographic[cam.id]=0
        m.cam_fovy[cam.id]=69
        a=np.pi/4
        R=np.array([[0,-1,0],[np.sin(a),0,np.cos(a)],[-np.cos(a),0,np.sin(a)]]).T
        mj.mju_mat2Quat(m.cam_quat[cam.id],R.ravel())
        self.rr=mj.Renderer(m,width=480,height=300)
    def snap(self):
        r=self.rr
        views=[]
        for name in ('view2','wrist_cam_left','wrist_cam_right'):
            r.update_scene(self.w.d,camera=name)
            im=r.render().copy()
            r.enable_depth_rendering()
            dep=r.render().copy()
            r.disable_depth_rendering()
            views.append((im,dep))
        return views

def probe(fault):
    w=ready()
    rig=Rig(w);eye=Sight()
    def check(stage):
        v=rig.snap()
        if stage=='open':eye.open=v
        print(fault,stage,info(w),eye.read(v),flush=True)
    try:
        src,dst,x,y,reach=w.transfer
        travel(w,0,src,150,0,900)
        fingers(w,0)
        check('table')
        travel(w,0,src,0,90,700)
        check('lift')
        slide(w,0,x,y+reach,0,90,-reach)
        travel(w,1,dst,150,120,350)
        check('open')
        if fault:
            for _ in range(600):w.step()
        else:fingers(w,1)
        check('grip')
        travel(w,1,dst,120,132,200)
        check('probe')
        travel(w,1,dst,132,120,200)
        check('back')
        fingers(w,0,False)
        slide(w,0,x,y,0,90,140)
        for _ in range(500):w.step()
        check('alone')
        slide(w,1,x,y,0,120,60)
        for _ in range(250):w.step()
        check('carry')
    finally:rig.rr.close()
if __name__=='__main__':
    for b in (False,True):probe(b)
