"""Procedural MuJoCo fixtures and isolated evaluation truth, millimetres."""
from .dual_offset import Dual,DATA,np
from copy import deepcopy

def create(seed,span=40):
    rng=np.random.default_rng(seed)
    keys=[5,103] if seed%4<2 else [5,5] if seed%4==2 else [103,103]
    if seed%2:keys.reverse()
    layout=[]
    def generate(root):
        for j,key in enumerate(keys):
            body=root.find("worldbody/body[@name='%s']"%('left_item','object')[j])
            template=body.find('geom')
            body.remove(template)
            flat=key==5
            half=rng.uniform(42,55)
            ext=rng.uniform(17,31)
            width=rng.uniform(28,37) if flat else rng.uniform(44,49)
            # Interchangeable end features: broad tool head / reduced bottle neck.
            cap=rng.uniform(49,63) if flat else rng.uniform(18,32)
            if seed%3==2:
                half=rng.uniform(32,38)
                ext=rng.uniform(36,46)
            sign=rng.choice([-1,1])
            parts=[(0,2*half,width),(sign*(half+ext/2),ext,cap)]
            if seed%3==1:
                parts.append((-sign*(half+6),12,cap*.9))
            h=32 if flat else width
            for pos,length,w in parts:
                g=deepcopy(template)
                g.set('pos',f'{pos/1000} 0 0')
                g.set('size',' '.join(str(x/2000) for x in ([h,w,length] if flat else [w,length])))
                g.set('mass',str(.00356223*length/sum(t[1] for t in parts)))
                g.set('rgba','%.3f %.3f %.3f 1'%tuple(rng.uniform(.12,.90,3)))
                body.append(g)
            layout.append((parts,h))
    w=Dual(DATA,keys[1],left=keys[0],customize=generate)
    for p in [w.pose,w.left_pose]:
        a=2*np.arctan2(p[6],p[3])+np.deg2rad(rng.uniform(-9,9))
        p[3:]=[np.cos(a/2),0,0,np.sin(a/2)]
        p[2]=-.208
    w.reset(rng.integers(-span,span+1,(2,2)).tolist())
    return w,layout

def score(w,layout,obs):
    rows=[]
    for idx,(parts,height),obj in zip(w.body,layout,obs):
        a=w.d.xmat[idx].reshape(3,3)[:2,0]
        origin=w.d.xpos[idx,:2]*1000
        axis=np.degrees(np.arctan2(a[1],a[0]))
        ref=[sum(t[1] for t in parts),max(t[2] for t in parts),height]
        local=[]
        for s in obj['sections']:
            u=(s['xy']-origin)@a
            hit=[width for p,length,width in parts if abs(u-p)<=length/2]
            if hit:local.append(abs(hit[0]-s['width']))
        rows.append(dict(reference=ref,absolute=np.abs(np.subtract(ref,obj['size'])).round(2).tolist(),
            angle=round(abs((obj['axis']-axis+90)%180-90),2),local=local))
    return rows
