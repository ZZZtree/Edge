from tilted import *
from brain_guard import Guarded,Program
import crowded
angles=[0,15,30,-30] if len(sys.argv)<3 else [45,-45]
def aim(b,deg):
    guard()
    a=np.deg2rad(deg)
    mount(b,0,.89*np.tan(a))
    cid=b.m.camera('view2').id
    b.m.cam_pos[cid]=T+.89*np.array([0,np.sin(a),np.cos(a)])
    mj.mj_forward(b.m,b.d)
    np.testing.assert_allclose(b.d.cam_xpos[cid]-.89*b.d.cam_xmat[cid].reshape(3,3)[:,2],T,atol=1e-6)
def capture(b,deg,wrists):
    aim(b,deg)
    rr=b.rend
    rr.update_scene(b.d,camera='view2')
    rgb=rr.render()
    rr.enable_depth_rendering();z=rr.render();rr.disable_depth_rendering()
    c=b.d.camera('view2')
    return wrists+[(rgb,z,c.xpos.copy(),c.xmat.copy().reshape(3,3))]
def static(n):
    guard()
    items,bins,i,a=sample(n)
    b=World(items,bins,i)
    try:
        wrists=RGBBench.capture(b,b.d)[:2]
        for deg in angles:
            f=capture(b,deg,wrists)
            rec=dict(n=n,i=i,deg=deg)
            for policy in ('top','original','adaptive'):
                o=detect(prepare(f,CAT[i][3],True,None,policy),b.seed,.255,True)
                if o:rec[policy]=[round(float(1000*np.linalg.norm(np.subtract(o['xyz'],b.d.xpos[b.obj]))),2),round(abs((o['yaw']-items[i][2]+90)%180-90),2),o.get('top_weight',0),o['pixels'][2]]
            print(json.dumps(rec),flush=True)
    finally:b.close()
def lift(deg):
    items,bins,i,a=sample(3)
    b=World({101:items[101]},bins,101)
    b.vision='raw';b.remember=True;b.rig_policy='original'
    try:
        aim(b,deg)
        r=run_one(b,'抬升','union')
        print(json.dumps(dict(deg=deg,ok=r['ok'],obs=r.get('obs'),reasons=[x['reason'] for x in r['trace']],mm=[x['delta'][2] for x in r['trace']]),default=float),flush=True)
    finally:b.close()
if __name__=='__main__':
    if sys.argv[1]=='static':
        for n in range(270,297):static(n)
    else:
        def fixed(self,r,start):
            guard()
            return Program.plan(self,r,start)
        Guarded.plan=fixed
        opts=crowded.options
        def first(b,o,k,a,p):
            return opts(b,o,k,a,p)[:3] if p=='union' else opts(b,o,k,a,p)
        crowded.options=first
        for deg in angles:lift(deg);time.sleep(1)
