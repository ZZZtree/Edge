import sys
sys.path.insert(0,'v23')
from stack import Kitchen,sense,mj,np
from pantry import SLOTS,TOP
from pantry_view import View
from PIL import Image
names=['red','blue','green']
class Robot:
 def __init__(self,layout):
    self.r=r=Kitchen(layout)
    for i,color in enumerate([[.94,.03,.02,1],[.07,.2,.9,1],[.02,.79,.09,1]]):
        r.m.geom(f'pack{i}').rgba[:]=color
    for _ in range(80):r.drive()
    self.cam=View(r)
    self.col=None
    self.pose=0
    self.held=None
    self.low=False
    self.moves=[]
    self.events=[]
 def frame(self,path):
    mj.mj_forward(self.r.m,self.r.d)
    Image.fromarray(self.cam.render()).save(path)
 def status(self):
    return dict(column=self.col,height='low' if self.low else 'high',hands='closed' if self.pose else 'open',
       contacts={names[i]:len(self.r.touch(i)) for i in range(3) if self.r.touch(i)})
 def interp(self,n,k,y,z):
    r=self.r
    k0=self.pose
    y0,z0=r.goal.copy()
    for j in range(1,n+1):
        t=j/n;t=t*t*(3-2*t)
        r.waypoint(k0+(k-k0)*t)
        r.goal[:]=[y0+(y-y0)*t,z0+(z-z0)*t]
        r.drive()
    self.pose=k
 def tool(self,op):
    r=self.r
    k=self.pose
    y,z=r.goal.copy()
    if op.startswith('goto_'):
        c=int(op[-1])
        if self.low:return 'blocked: lateral collision risk'
        if self.held is not None and len(r.touch(self.held))!=2:return 'fault: lost contact'
        self.interp(480 if k else 245,k,SLOTS[c-1],z)
        self.col=c
    elif op=='down':
        if not self.col:return 'blocked: no column selected'
        if self.low:return 'blocked: already low'
        nearby=[i for i in range(3) if i!=self.held and abs(r.xyz(i)[1]-y)<.12]
        surface=max([TOP]+[r.xyz(i)[2]+.08 for i in nearby])
        h=max(0,surface-TOP-(0 if k else .16))
        if k and nearby:h+=.011
        if h>.34:return 'blocked: rail limit'
        self.interp(230 if k else 235,20 if k else 0,y,h)
        self.low=True
    elif op=='close':
        if k:return 'blocked: already closed'
        self.interp(300,20,y,z)
        self.interp(90,20,y,z)
        ids=[i for i in range(3) if len(r.touch(i))==2]
        if len(ids)!=1:return 'fault: no unique grasp'
        self.held=ids[0]
    elif op=='up':
        self.interp(210 if k else 220,42 if k else 0,y,.336)
        self.low=False
    elif op=='open':
        if self.held is not None and not self.low:return 'blocked: drop hazard'
        self.interp(280,0,y,z)
        if self.held is not None:
            self.moves.append((self.held,self.col))
            self.held=None
    else:raise ValueError(op)
    if self.held is not None and len(r.touch(self.held))!=2:return 'fault: grip lost'
    return 'ok'
 def observe_end(self):
    r=self.r
    start=np.array([r.xyz(i) for i in range(3)])
    drift=0.
    for j in range(110):
        r.drive()
        drift=max(drift,float(np.linalg.norm(np.array([r.xyz(i) for i in range(3)])-start,axis=1).max()))
    try:layout=sense(r)
    except ValueError:layout=None
    return dict(layout=layout,drift_mm=drift*1000,free=not self.pose and not any(r.touch(i) for i in range(3)),released=self.moves)
