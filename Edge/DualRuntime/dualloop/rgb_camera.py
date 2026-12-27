from .sight_probe import Rig
from .dual_offset import mj
class ColorRig(Rig):
    def __init__(self,w):
        super().__init__(w)
        self.rr.close()
        w.m.vis.global_.offwidth=960
        w.m.vis.global_.offheight=600
        self.rr=mj.Renderer(w.m,width=960,height=600)
        mj.mj_forward(w.m,w.d)
    def snap(self):
        out=[]
        for name in ('view2','wrist_cam_left','wrist_cam_right'):
            self.rr.update_scene(self.w.d,camera=name)
            im=self.rr.render().copy()
            im.flags.writeable=False
            out.append(im)
        return tuple(out)
if __name__=='__main__':
    from .tidy import setup,DATA,np
    import cv2
    w=setup(42,2,span=15,rgb=True);rig=ColorRig(w)
    views=rig.snap();rig.rr.close()
    print(w.items)
    np.savez_compressed(DATA/'rgb0.npz',*views)
    for im in views:
        h,s,v=cv2.split(cv2.cvtColor(im,cv2.COLOR_RGB2HSV))
        for a,b in [(94,115),(57,82),(6,22)]:
            mask=((h>=a)&(h<=b)&(s>120)&(v>38)).astype('uint8')
            print(a,[r.tolist() for r in cv2.connectedComponentsWithStats(mask)[2][1:] if r[-1]>220][:7])
