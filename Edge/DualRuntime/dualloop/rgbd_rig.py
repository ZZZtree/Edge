"""Simulated calibrated RGB-D capture, no object metadata in frames."""
from .dual_offset import mj,np,make,DATA
import cv2
SCAN=np.array([[.045695,.2329,-.20829,-1.69025,1.05664,-.74822,.07478],
               [-.044365,.23333,.21218,-1.69079,-1.05704,-.75198,-.0747]])
def scan_pose(w,back=False):
    for a in np.linspace(0,1,750):
        a=a*a*(3-2*a)
        if back:a=1-a
        w.cmd[:,:7]=w.home[:,:7]*(1-a)+SCAN*a
        w.step()
    for _ in range(180):w.step()

def frames(w,angles,yaw=0,roll=0):
    m,d=w.m,w.d
    def capture(name):
        rr.update_scene(d,camera=name)
        im=rr.render().copy()
        rr.enable_depth_rendering()
        dep=rr.render().copy()
        rr.disable_depth_rendering()
        i=m.camera(name).id
        return im,dep,d.cam_xpos[i].copy(),d.cam_xmat[i].reshape(3,3).copy(),float(m.cam_fovy[i])
    with mj.Renderer(m,width=640,height=400) as rr:
        wrists=[capture('wrist_cam_'+s) for s in ('left','right')]
        head={}
        # virtual head camera. Native head optical center for tilted views.
        ref=d.camera('head_realsense_rgb').xpos.copy()
        cam=m.camera('view2')
        i=cam.id
        m.cam_orthographic[i]=0
        m.cam_fovy[i]=69
        for angle in angles:
            a=np.deg2rad(angle)
            cam.pos[:]=[.45,0,.50] if angle==90 else ref
            R=np.array([[0,-1,0],[np.sin(a),0,np.cos(a)],[-np.cos(a),0,np.sin(a)]]).T
            from scipy.spatial.transform import Rotation
            R=Rotation.from_euler('z',yaw,degrees=True).as_matrix()@R@Rotation.from_euler('z',roll,degrees=True).as_matrix()
            mj.mju_mat2Quat(m.cam_quat[i],R.ravel())
            mj.mj_forward(m,d)
            head[angle]=capture('view2')
    return wrists,head

def cloud(frame):
    im,z,p,R,fov=frame
    h,b=z.shape
    f=h*.5/np.tan(np.deg2rad(fov/2))
    y,x=np.nonzero((z>.06)&(z<1.6))
    xyz=np.c_[(x-(b-1)*.5)/f,((h-1)*.5-y)/f,-np.ones(len(x))]*z[y,x,None]@R.T+p
    X,Y,Z=xyz.T
    idx=(X>.26)&(X<.68)&(abs(Y)<.64)&(abs(Y)>.14)&(Z>-.26)&(Z<-.14)
    return xyz[idx]*1000

def roi(pts,side):
    x,y,z=pts.T
    return pts[(y*side>140)&(z>-230)&(z<-165)]

if __name__=='__main__':
    w,o,s=make('pair',501,80)
    scan_pose(w)
    wrists,head=frames(w,[90,30,45,60])
    print(o,w.d.xpos[w.body])
    for n,f in zip([0,1,*head],[*wrists,*head.values()]):
        cv2.imwrite(str(DATA/f'view{n}.jpg'),f[0][:,:,::-1])
        xyz=cloud(f)
        print(n,f[2],-f[3][:,2],np.histogram(xyz[:,2],bins=np.arange(-260,-130,10))[0])
        for side in [1,-1]:
            pts=roi(xyz,side)
            if len(pts):print(side,len(pts),np.round(np.percentile(pts,[1,99],axis=0),1))
    scan_pose(w,True)
    print(w.d.xpos[w.body])
