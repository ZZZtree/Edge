"""Single free cylinder in the two-hand MuJoCo rig. Simulation only."""
from .dual_offset import DATA,Dual,adapt,np,mj
from .dual_tasks import grip,gate,require
from scipy.spatial.transform import Rotation as Rot

def scene(length=420,radius=24.5,x=435,y=0):
    def cylinder(root):
        b=root.find("worldbody/body[@name='object']")
        for g in b.findall('geom'):b.remove(g)
        from xml.etree.ElementTree import SubElement
        SubElement(b,'geom',type='cylinder',size=f'{radius/1000} {length/2000}',mass='.0105',quat='.70710678 .70710678 0 0',rgba='.95 .44 .08 1')
    w=Dual(DATA,103,True,customize=cylinder)
    w.ends[1]=w.ends[0]
    w.pose[2]=-.235+radius*.001
    w.reset((x-435,y))
    w.half=length/2
    return w

def info(w):
    obj=w.d.body("object")
    offset=obj.xmat.reshape(3,3)[:,1]*w.half
    center=obj.xpos*1000
    return np.round(center,1).tolist(),round(center[2]-abs(offset[2])-w.heights[0],1),w.tail[-1][0]

def solve(w,x,dist):
    adapt(w,[[x-435,dist-321],[x-435,321-dist]],[(32,[435,321]),(-32,[435,-321])])
    w.path=w.path_cmd

if __name__=='__main__':
    w=scene()
    orig=w.path.copy()
    for x in [435,470,500,400]:
        for dist in [300,220,160,120]:
            w.path=orig.copy()
            try:
                solve(w,x,dist)
                print(x,dist,'ok',w.path[0,1570,:7].round(2))
            except Exception as e:print(x,dist,str(e))
