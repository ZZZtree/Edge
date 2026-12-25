import sys,ctypes as C,time,numpy as np
from pathlib import Path
from f2g_pose import PoseEstimator
base=next(Path.home().glob('EdgeHarness-*/v2.2-pool/rc365/ch45'))
sys.path.insert(0,str(base))
from loop import Scheduler,Request,ns

class Service:
    def __init__(self):
        self.lib=C.CDLL(str(base/'libeh45.so'))
        self.lib.create41.restype=C.c_void_p
        for op in [self.lib.cancel41,self.lib.destroy41]:
            op.argtypes=[C.c_void_p];op.restype=None
        self.model=PoseEstimator('/dev/shm/edgepose/f2g-pose.pt')
        self.queue=Scheduler(self,[])
        self.queue.change('new','object-pose')
        self.cache={}
        self.calls=0
    def run(self,h):
        return self.predict(*self.payload)
    def predict(self,frames,j,shape):
        rgb,z,p,R,*intr=frames[j]
        k=150/np.tan(np.deg2rad(intr[0]/2 if intr else 16))
        self.calls+=1
        y=self.model.predict(rgb,z,[k,k,199.5,149.5],frames.masks[j],1.,return_shape=shape)
        M=R@np.diag([1,-1,-1])
        axis=M@y['rotation'][:,np.argmax(y['size_m'])]
        return dict(xyz=(p+M@y['translation_m']).tolist(),yaw=float(np.degrees(np.arctan2(axis[1],axis[0]))%180-90),size=(1000*y['size_m']).tolist(),points=len(y.get('points_cam_m',[])))
    def request(self,frames,j,shape=False):
        # Single synchronous producer. Only reuse an identical immutable frame bundle.
        if getattr(self,'last',None) is not frames:
            self.cache.clear();self.last=frames
        if (j,shape) not in self.cache:
            q=self.queue;t=ns()
            self.payload=(frames,j,shape)
            h=q.submit(Request(q.task,q.rev,q.epoch,self.calls,t,t+10000000000,'pose','rgbd',(),model='F2G-Pose',skill='pose'))
            if not h.done.wait(20):raise TimeoutError()
            if h.status!='ready':raise RuntimeError(str(q.events[-3:]))
            self.cache[j,shape]=h.result
        return self.cache[j,shape]

    def refine(self,frames,o):
        indices=sorted([j for j,m in enumerate(frames.masks) if np.count_nonzero(m)>=70],key=lambda j:-np.count_nonzero(frames.masks[j]))
        v=np.array(o['xyz'])
        pts=[v]
        for j in indices[:2]:
            y=self.request(frames,j)
            if np.linalg.norm(np.subtract(y['xyz'],v))<.025:pts.append(y['xyz'])
        return dict(o,xyz=np.mean(pts,axis=0).tolist(),neural_views=len(pts)-1)
