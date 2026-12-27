"""Geometric tabletop detector. Input calibrated depth/RGB frames only, mm output."""
import cv2,numpy as np
from scipy.optimize import least_squares
from .rgbd_rig import cloud

def estimate(pts,side):
    # Dominant horizontal support surface in a calibrated base workspace.
    if len(pts)<90:raise ValueError('no_depth')
    z=pts[:,2]
    table=np.histogram(z,bins=np.arange(-260,-160,1))[0].argmax()-260
    plane=np.median(z[(z>=table-1)&(z<table+2)])
    p=pts[(z>plane+5)&(z<plane+75)&(pts[:,1]*side>140)]
    if len(p)<90:raise ValueError('too_few_points')
    # Occupancy components reject isolated returns and disjoint clutter.
    ij=np.floor((p[:,:2]+800)/4).astype(int)
    occ=np.zeros((400,400),np.uint8)
    occ[tuple(ij.T)]=1
    _,lab=cv2.connectedComponents(cv2.dilate(occ,np.ones((3,3),np.uint8)))
    ids=lab[tuple(ij.T)]
    sizes=np.bincount(ids)
    if sum(sizes>80)>1:raise ValueError('ambiguous')
    p=p[ids==sizes.argmax()]
    top=np.percentile(p[:,2],99)
    # Scale the thickness of the top slice with measured support depth noise.
    spread=np.median(np.abs(z[np.abs(z-plane)<2]-plane))
    flat=np.mean(p[:,2]>top-2.5)>.38 if spread>.07 else np.mean(p[:,2]>top-1.2)>.40
    sample=p[p[:,2]>top-1.2] if flat else p
    if len(sample)<50:raise ValueError('sparse')
    center,size,angle=cv2.minAreaRect(np.float32(sample[:,:2]))
    theta=np.deg2rad(angle+90*(size[1]>size[0]))
    c=np.array(center)
    def unit(t):return np.array([np.cos(t),np.sin(t)])
    if not flat:
        # Fit the curved central surface, ignoring end faces and rounded caps.
        q=p[np.abs((p[:,:2]-c)@unit(theta))<max(size)*.30]
        if len(q)<30:raise ValueError('no_arc')
        def err(v):
            t,shift,zc,r=v
            return np.hypot((q[:,:2]-c)@unit(t+np.pi/2)-shift,q[:,2]-zc)-r
        t,h,zc,r=least_squares(err,[theta,0,(top+plane)/2,(top-plane)/2],
            bounds=([theta-.25,-24,plane+6,7],[theta+.25,24,plane+42,40]),loss='soft_l1').x
        c+=unit(t+np.pi/2)*h
        theta=t
        width=2*r
    else:
        zc=(top+plane)/2
        width=min(size)
    u=unit(theta)
    edge=(sample[:,:2]-c)@u
    lo,hi=np.percentile(edge,[.25,99.75])
    c+=u*(lo+hi)/2
    if not (18<width<70 and 55<hi-lo<180 and abs(plane+235)<5):raise ValueError('unsupported')
    return dict(xy=c.tolist(),z=float(zc),flat=bool(flat),width=float(width),length=float(hi-lo),
        axis=float(np.rad2deg(theta)%180),points=len(p),plane=float(plane))

def measure(frames):
    clouds=[cloud(f) for f in frames]
    pts=np.vstack(clouds)
    result=[]
    for s in (1,-1):
        # The narrower-FOV head resolves planar top faces better than wrist cameras.
        # Curved surfaces benefit from seeing both edges through several views.
        try: head=estimate(clouds[0],s)
        except ValueError as e:
            if str(e)=='ambiguous':raise
            head=None
        if head and (head['flat'] or len(frames)==1):
            head['source']='head'
            result.append(head)
        else:
            fused=estimate(pts,s)
            if head and np.linalg.norm(np.subtract(head['xy'],fused['xy']))>15:
                raise ValueError('disagree')
            fused['source']='combined'
            result.append(fused)
        if len(clouds)>1:
            try: wrist=estimate(np.vstack(clouds[1:]),s)
            except ValueError: wrist=None
            if wrist:
                delta=float(np.linalg.norm(np.subtract(wrist['xy'],result[-1]['xy'])))
                result[-1]['wrist_delta_mm']=round(delta,2)
                if delta>12:raise ValueError('head_wrist_calibration_conflict')
    return result

def plan(observations):
    # Select a demonstrated grasp family from the depth profile, never a simulator ID.
    from .dual_offset import DATA
    paths=[];offsets=[];labels=[]
    for j,obj in enumerate(observations):
        key=5 if obj['flat'] else 103
        with np.load(DATA/f'{key}.npz') as seed:
            path=seed['cmd'].copy()
            base=seed['pose'][:2]*1000
        if not j:
            base[1]*=-1
            path[:,[0,2,4,6]]*=-1
        offsets.append((obj['xy']-base).tolist())
        paths.append(path)
        labels.append('盒' if obj['flat'] else '罐')
    return np.array(paths),offsets,labels
