import sys
sys.path.insert(0,'v23')
from stack import Kitchen,Place,START,sense,mj,np
from pantry_view import View
from PIL import Image
class Sim:
 def __init__(self):
    self.r=r=Kitchen(START)
    for i,color in enumerate([[.94,.03,.02,1],[.07,.2,.9,1],[.02,.79,.09,1]]):
        r.m.geom(f'pack{i}').rgba[:]=color
    for _ in range(80):r.drive()
    self.state=sense(r)
    self.cam=View(r)
    self.a=None
 def snap(self,path):
    mj.mj_forward(self.r.m,self.r.d)
    Image.fromarray(self.cam.render()).save(path)
 def step(self,skill):
    if skill=='grasp_red':
        src,dst=[next(k for k,c in enumerate(self.state) if i in c) for i in [0,2]]
        self.a=Place(self.r,self.state,(0,src,dst))
    a=self.a
    end={'grasp_red':870,'lift':1080,'move_above_green':1560,'lower':1790,'release':2400}[skill]
    for _ in range(end-a.i):a.tick()
    r=self.r
    p,g=r.xyz(0),r.xyz(2)
    both=len(r.touch(0))==2
    delta=p-g
    ok={'grasp_red':both,'lift':both and delta[2]>.2,
        'move_above_green':both and delta[2]>.2 and np.linalg.norm(delta[:2])<.035,
        'lower':both and .145<delta[2]<.21 and np.linalg.norm(delta[:2])<.035}.get(skill)
    return dict(ok=bool(ok),both=both,delta_mm=(delta*1e3).round(2).tolist()) if skill!='release' else a.result()
if __name__=='__main__':
 s=Sim()
 s.snap('mini/start.jpg')
 s.cam.close()
