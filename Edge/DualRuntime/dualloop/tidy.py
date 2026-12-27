"""Continuous MuJoCo table cleanup, no object pose writes after initial reset."""
from .rod_handoff import *
from .dual_offset import Dual,mj
from xml.etree import ElementTree as ET
from .sight_probe import Rig
from .sight_gate import VisualGate

def setup(seed,cols=1,mixed=False,span=None,rgb=False,stations=None):
    rng=np.random.default_rng(seed)
    items={}
    xs=stations or [435,575][:cols]
    for c,x in enumerate(xs):
        for hand,s in enumerate([1,-1]):
            items[f'p{c}{hand}']=(x+int(rng.integers(-12,13)),s*(385+int(rng.integers(-12,13))),100,24.5)
        if c<2:items[f't{c}']=((435,575)[c] if stations else x,(-1 if c==0 else 1)*100,350,24.5)
    if span is not None:
        # Separate layout stream. Preserve the original benchmark when span is None.
        rng=np.random.default_rng(seed)
        for key,(_,sy,l,r) in items.items():
            x=((435,575) if stations and key.startswith('t') else xs)[int(key[1])]
            y=(385 if key.startswith('p') else 100)*(1 if sy>0 else -1)
            dx,dy=map(int,rng.integers(-span,span+1,2))
            items[key]=(x+dx,y+dy,l,r)
    def custom(root):
        world=root.find('worldbody')
        for geom in world.find("body[@name='table']").findall('geom'):
            geom.set('condim','6')
            geom.set('friction','1 .003 .001')
        obj=world.find("body[@name='object']")
        for g in obj.findall('geom'):obj.remove(g)
        for key,(x,y,l,r) in items.items():
            if key=='t0':b=obj
            else:
                b=ET.SubElement(world,'body',name=key,pos=f'{x*.001} {y*.001} -.2102')
                ET.SubElement(b,'freejoint')
            if mixed and key in ('p00','p11'):
                ET.SubElement(b,'geom',type='box',size='.021 .05 .0245',mass='.0105',rgba='.65 .12 .48 1')
                continue
            ET.SubElement(b,'geom',type='cylinder',size=f'{r*.001} {l*.0005}',mass='.0105',quat='.70710678 .70710678 0 0',rgba='.95 .44 .08 1' if key.startswith('t') else ('.12 .45 .81 1' if y>0 else '.12 .75 .32 1'))
    w=Dual(DATA,103,True,customize=custom)
    w.pose[2]=-.2105
    w.home[:,7:]=w.path[:,1570,7:]
    for j in range(2):
        x,y,*_=items['p0'+str(j)]
        q=build(w,435,550,0,200)[20] if rgb else build(w,x,abs(y),0)[15]
        w.home[j,:7]=mirror(q) if j else q
    w.reset((items['t0'][0]-435,items['t0'][1]))
    w.goals={k:((((435,575) if stations and k.startswith('t') else xs)[int(k[1])] if span is not None else x),(1 if y>0 else -1)*(545 if k.startswith('p') else -100)) for k,(x,y,_,_) in items.items()}
    w.items=items
    w.trace=[]
    w.pos=lambda k:np.round(w.d.body('object' if k=='t0' else k).xpos*1000,1).tolist()
    w.mark=lambda label:mark(w,label)
    return w
def mark(w,label):
    event=dict(label=label,tick=w.ticks,poses={k:w.pos(k) for k in w.items})
    w.trace.append(event)
    print(label,event['poses'],flush=True)
def move(w,paths,n):
    for f in np.linspace(0,1,n):
        for j,z,a,b in paths:
            t=(a+(b-a)*f*f*(3-2*f))/10
            k=min(int(t),len(z)-2)
            q=z[k]+(t-k)*(z[k+1]-z[k])
            w.cmd[j,:7]=mirror(q) if j else q
        w.step()
def blend(w,arms,n=700):
    start=w.cmd.copy()
    for t in np.linspace(0,1,n):
        for j,q in arms.items():w.cmd[j,:7]=start[j,:7]+t*t*(3-2*t)*((mirror(q) if j else q)-start[j,:7])
        w.step()
def close(w,hands,shut):
    for t in (range(1570,2170) if shut else range(2169,1569,-1)):
        for j in hands:w.cmd[j,7:]=w.path[j,t,7:]
        w.step()
def wait(w,n):
    for _ in range(n):w.step()
def pair(w,c,hands=(0,1)):
    start={};end={}
    for j in hands:
        x,y,*_=w.items[f'p{c}{j}']
        start[j]=build(w,x,abs(y),0)
        end[j]=build(w,w.goals[f'p{c}{j}'][0],545,0)
    if c or w.ticks:blend(w,{j:p[15] for j,p in start.items()})
    move(w,[(j,p,150,0) for j,p in start.items()],900)
    close(w,hands,True)
    move(w,[(j,p,0,100) for j,p in start.items()],700)
    w.mark('lift'+str(c))
    blend(w,{j:p[10] for j,p in end.items()},800)
    w.mark('carry'+str(c))
    move(w,[(j,p,100,24) for j,p in end.items()],650)
    close(w,hands,False)
    move(w,[(j,p,24,150) for j,p in end.items()],750)
    wait(w,300)
    w.mark('placed'+str(c))
if __name__=='__main__':
    w=setup(42,2);w.mark('start')
    pair(w,0);pair(w,1)
