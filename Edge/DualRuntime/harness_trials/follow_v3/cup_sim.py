from dualloop.tidy import Dual,DATA,ET,np,mj,build,mirror
from dualloop.rod_trial import fit,target
from dualloop.rgb_camera import ColorRig
import cv2,time
def world(root,shape):
    wb=root.find('worldbody')
    for g in wb.find("body[@name='object']").findall('geom'):
        g.attrib.update(rgba='0 0 0 0',contype='0',conaffinity='0')
    cup=ET.SubElement(wb,'body',name='demoCup',mocap='true',pos='.44 -.32 -.235')
    if shape!='cup':
        geom={'box':('box','.032 .026 .040','.06 .25 .95 1'),'can':('cylinder','.032 .04','.02 .6 .22 1')}[shape]
        ET.SubElement(cup,'geom',type=geom[0],size=geom[1],rgba=geom[2],pos='0 0 .04')
        return
    ET.SubElement(cup,'geom',type='cylinder',size='.031 .039',pos='0 0 .039',rgba='.85 .85 .85 1')
    ET.SubElement(cup,'geom',type='cylinder',size='.032 .001',pos='0 0 .079',rgba='1 .01 .85 1')
    ET.SubElement(cup,'geom',type='cylinder',size='.025 .001',pos='0 0 .080',rgba='.22 .21 .23 1')

def observe(rgb):
    # fixed calibration; known rim height, workspace units mm
    h,s,v=cv2.split(cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV))
    mask=((h>=143)&(h<161)&(s>105)&(v>65)).astype('uint8')
    contours=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
    hits=[]
    for c in contours:
        if len(c)<5 or cv2.contourArea(c)<230: continue
        (u,v),(a,b),_=cv2.fitEllipse(c)
        if not (14<a<60 and 32<b<90 and cv2.contourArea(c)>.59*a*b):continue
        xy=plane(u,v)
        if 340<xy[0]<600 and -465<xy[1]<-170:hits.append(xy)
    return hits[0] if len(hits)==1 else None

def plane(u,v):
    f=300/np.tan(np.deg2rad(34.5))
    k=(v+.5-300)/f
    return np.array([25.43+447.04*(1-k)/(1+k),-.1+(479.5-u)*447.04*2**.5/f/(1+k)])

class Sim:
    def __init__(self,shape='cup'):
        w=self.w=Dual(DATA,103,True,customize=lambda r:world(r,shape))
        w.home[:,7:]=w.path[:,1570,7:]
        q=build(w,435,430,0,200)[20]
        w.home[0,:7]=q
        w.home[1,:7]=mirror(q)
        w.reset()
        self.rig=ColorRig(w)
        self.idx=w.m.body('demoCup').mocapid[0]
        self.ref=target(w,1570,0,0,0,j=1)[0]
    def snap(self,xy):
        w=self.w
        w.d.mocap_pos[self.idx,:2]=np.asarray(xy)/1000
        mj.mj_forward(w.m,w.d)
        r=self.rig.rr
        r.update_scene(w.d,camera='view2')
        head=r.render().copy()
        # Wrist previews refresh at 1/5 rate, never used as fresh control input.
        if w.ticks%200==0 or not hasattr(self,'wrists'):
            self.wrists=[]
            for cam in ('wrist_cam_left','wrist_cam_right'):
                r.update_scene(w.d,camera=cam)
                self.wrists.append(r.render().copy())
        return [head,*self.wrists]
    halt=None
    def move(self,xyz,speed,left=None):
        w=self.w
        if xyz is not None:
            x,y,z=xyz
            err,q=fit(w,target(w,1570,x,-y,z,j=1),w.cmd[1,:7],1)
            if not np.isfinite(err) or err>1: return False
            delta=q-w.cmd[1,:7]
            delta/=max(1,np.max(abs(delta))/(.04*speed))
        start=w.cmd[0,:7].copy()
        for step in range(40):
            if self.halt is not None and self.halt.is_set():return False
            if left is not None:w.cmd[0,:7]=start+(left-start)*((step+1)/40)
            if xyz is not None:w.cmd[1,:7]+=delta/40
            w.step()
            for a,b in w.d.contact.geom:
                names=w.geoms[a],w.geoms[b]
                if 'demoCup' in names and any(n.startswith(('r_','l_')) for n in names):raise RuntimeError('hand touched cup')
        w.snapshots.clear()
        return True
    def actual(self):
        return (self.w.d.body('r_arm_link7').xpos-self.ref)*1000
    def close(self):self.rig.rr.close()

