"""Unknown-object grasp proposals. No simulator objects, seeds or IDs."""
import numpy as np
from .rgbd_rig import cloud
from .rgbd_local import estimate,plan

def sections(clouds,side):
    pts=np.vstack(clouds)
    try: ref=estimate(clouds[0],side)
    except ValueError:
        ref=estimate(pts,side)
    if not ref['flat']:
        ref=estimate(pts,side)
    def crop(p):
        return p[(p[:,1]*side>140)&(p[:,2]>ref['plane']+5)&(p[:,2]<-160)]
    P=crop(pts)
    if len(clouds)>1:
        try: wrist=estimate(np.vstack(clouds[1:]),side)
        except ValueError: wrist=None
        if wrist and np.linalg.norm(np.subtract(ref['xy'],wrist['xy']))>12:raise ValueError('head_wrist_conflict')
    theta=np.deg2rad(ref['axis'])
    u=np.array([np.cos(theta),np.sin(theta)])
    v=np.array([-u[1],u[0]])
    a=P[:,:2]@u
    b=P[:,:2]@v
    lo,hi=np.percentile(a,[.2,99.8])
    mid=(lo+hi)/2
    z=P[:,2]-ref['plane']
    width=np.ptp(np.percentile(b,[.2,99.8]))
    height=np.percentile(z,99.5)
    # Local contact surfaces on a sliding transverse section.
    profile=[]
    for x in np.linspace(lo+6,hi-6,13):
        ids=np.abs(a-x)<6
        if ids.sum()<10:continue
        B=b[ids];Z=z[ids]
        L,H=np.percentile(B,[1,99])
        center=(H+L)/2
        thick=H-L
        high=np.percentile(Z,98)
        if not ref['flat']:
            # Least-squares circular cross section for curved sides.
            y=B-center
            h=Z-height/2
            mat=np.c_[2*y,2*h,np.ones(len(y))]
            dy,dz,c=np.linalg.lstsq(mat,y*y+h*h,rcond=None)[0]
            diameter=2*np.sqrt(max(0,c+dy*dy+dz*dz))
            if abs(dy)<8 and 0.8*thick<diameter<1.65*thick:
                center+=dy
                thick=diameter
        profile.append(dict(xy=(u*x+v*center).tolist(),along=float(x-mid),width=float(thick),top=float(high)))
    candidates=[]
    for s in profile:
        pos=s['along']
        if abs(pos)>(hi-lo)/2-31:continue
        region=[p for p in profile if abs(p['along']-pos)<24]
        if len(region)<3:continue
        widths=[r['width'] for r in region]
        w=float(np.median(widths))
        if not 22<w<57:continue
        narrow=w<39
        cost=abs(pos)*.23+np.std(widths)*2+abs(w-(32 if narrow else 48))*.6+abs(s['top']-height)
        # Use the fitted long axis for a stable transverse center.
        c=np.array(s['xy'])
        c+=v*(np.median([np.dot(v,r['xy']) for r in region])-c@v)
        candidates.append(dict(xy=c.tolist(),along=pos,local_mm=w,cost=float(cost),flat=bool(narrow)))
    if not candidates:raise ValueError('no_grasp_band')
    candidates.sort(key=lambda c:c['cost'])
    return dict(axis=ref['axis'],size=[float(hi-lo),float(width),float(height)],sections=profile,
        candidates=candidates,center=(mid*u+np.median([np.dot(v,r['xy']) for r in profile])*v).tolist())

def propose(views):
    clouds=[cloud(f) for f in views]
    return [sections(clouds,side) for side in [1,-1]]

def choose(observations,center=False):
    picks=[dict(o['candidates'][0]) for o in observations]
    if center:
        for p,o in zip(picks,observations):p['xy']=o['center']
    path,offsets,labels=plan(picks)
    turns=[]
    for j,(p,o) in enumerate(zip(picks,observations)):
        base=(121 if p['flat'] else 122)*(-1 if j==0 else 1)
        turns.append(float((o['axis']-base+90)%180-90))
    if max(map(abs,turns))>22:raise ValueError('rotation_range')
    return path,offsets,turns,picks
