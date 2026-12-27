"""Command-only motion path. No simulator state or contact inputs."""
import numpy as np,time
from concurrent.futures import ThreadPoolExecutor
from .rod_trial import build,mirror,fit,target
from .color_perception import mask
import cv2
def prepare(robot,batch,obs):
    paths={}
    for key in batch:
        o=obs[key];j=int(o.y<0)
        if o.hue=='orange':
            y=max(125,o.length/2-50)
            paths[key]=(j,build(robot,o.x,y+abs(o.y),0),build(robot,o.x,y,0),y)
        else:
            paths[key]=(j,build(robot,o.x,abs(o.y),0),build(robot,getattr(robot,'stations',(435,575))[int(key[1])],545,0),0)
    return paths

class Player:
    def __init__(self,robot,initial,send,double):
        self.robot=robot;self.q=initial.copy();self.send=send
        self.pool=ThreadPoolExecutor(1) if double else None
        self.n=self.chunks=0;self.stall=0.
    def play(self,n,fn):
        def make(i):
            return i,np.stack([fn(t) for t in range(i,min(n,i+64))])
        first=None
        for i in range(0,n,64):
            self.control.check()
            t=time.monotonic()
            index,chunk=first.result() if first else make(i)
            self.stall+=time.monotonic()-t
            if index!=i or not np.isfinite(chunk).all() or np.max(abs(chunk[0,:,:7]-self.q[:,:7]))>.25:raise ValueError('chunk seam')
            if self.pool and i+64<n:first=self.pool.submit(make,i+64)
            for q in chunk:
                self.send(q);self.n+=1
            self.q=chunk[-1].copy();self.chunks+=1
    def move(self,paths,n):
        start=self.q.copy()
        def gen(t):
            cmd=start.copy();s=t/(n-1)
            for j,(z,a,b) in paths.items():
                f=(a+(b-a)*s*s*(3-2*s))/10
                i=min(int(f),len(z)-2)
                q=z[i]+(f-i)*(z[i+1]-z[i])
                cmd[j,:7]=mirror(q) if j else q
            return cmd
        self.play(n,gen)
    def blend(self,arms,n):
        start=self.q.copy();end=start.copy()
        for j,q in arms.items():end[j,:7]=mirror(q) if j else q
        self.play(n,lambda t:start+(end-start)*(t/(n-1))**2*(3-2*t/(n-1)))
    def fingers(self,hands,shut=True):
        start=self.q.copy()
        def cmd(t):
            q=start.copy()
            for j in hands:q[j,7:]=self.robot.path[j,1570+t if shut else 2169-t,7:]
            return q
        self.play(600,cmd)
    def wait(self,n):self.play(n,lambda t:self.q)
    def slide(self,j,x,y,z,dy):
        q=self.q[j,:7].copy()
        for d in np.linspace(0,dy,int(abs(dy)/10)+1)[1:]:
            err,p=fit(self.robot,target(self.robot,1570,x,y+d,z-210.55,j=j),q,j)
            if err>.45 or np.max(abs(p-q))>.25:raise RuntimeError('slide_ik')
            self.blend({j:mirror(p) if j else p},36)
            q=p
    def pair(self,paths,watch):
        a={j:z for j,z,b,y in paths.values()};b={j:b for j,z,b,y in paths.values()}
        self.blend({j:z[15] for j,z in a.items()},850)
        self.move({j:(z,150,0) for j,z in a.items()},900)
        watch('approach')
        self.fingers(a);self.move({j:(z,0,100) for j,z in a.items()},700)
        watch('lift')
        self.blend({j:z[10] for j,z in b.items()},800)
        watch('carry')
        self.move({j:(z,100,24) for j,z in b.items()},650)
        self.fingers(b,False);self.move({j:(z,24,150) for j,z in b.items()},750)
        self.wait(300);watch('done')
    def transfer(self,k,o,path,watch):
        src,a,b,y=path;dst=1-src;x=o.x
        def travel(j,z,h,t,n):self.move({j:(z,h,t)},n)
        self.blend({src:a[15],dst:b[15]},1300)
        travel(src,a,150,0,900);self.fingers([src]);watch('table')
        travel(src,a,0,90,700);watch('lift')
        self.slide(src,x,y+abs(o.y),90,-abs(o.y));watch('present')
        travel(dst,b,150,120,350);watch('open')
        self.fingers([dst]);watch('grip')
        travel(dst,b,120,132,200);watch('probe')
        travel(dst,b,132,120,200);watch('back')
        self.fingers([src],False);self.slide(src,x,y,90,140)
        self.wait(500);watch('alone')
        self.slide(dst,x,y,120,100);self.wait(250)
        request=watch('carry')
        dest=(435,575)[int(k[1])]
        # One bounded image-based correction at carry height, then reobserve before descent.
        dest+=request or 0.
        end=build(self.robot,dest,y+100,0)
        self.blend({dst:end[12]},300)
        if request:watch('aligned')
        travel(dst,end,120,26,800);self.fingers([dst],False)
        travel(dst,end,26,150,800);self.wait(500);watch('done')
