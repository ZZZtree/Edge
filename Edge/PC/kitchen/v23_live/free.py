"""Continuous work surface extension, simulation only. Coordinates in metres."""
import socket,argparse,json,math,os,sys,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cleanup as c
from pantry import Kitchen,ET,vec,np,mj
from contact import fast_touch
from jrun import commands,View,Render,stream,Process

def build(xml,w,table,template,cfg):
    c.build(xml,w,table,template,cfg)
    for i in (0,2):w.find(f".//geom[@name='pack{i}']").set("condim","4")
    rail=w.find("body[@name='carriage']")
    ET.SubElement(rail,'joint',name='depth',type='slide',axis='1 0 0',
                  range='-.09 .09',armature='2',damping='90')
    if cfg.get('novel'):
        b=w.find("body[@name='box2']")
        for extra in b.findall('geom')[1:]:b.remove(extra)
        g=b.find('geom')
        # Asymmetric convex prism. No shape label is passed to the gripper.
        poly=[(-.090,-.052),(-.068,-.078),(.048,-.078),(.094,-.036),
              (.094,.055),(.060,.078),(-.071,.078),(-.090,.043)]
        poly=cfg.get("polygon",poly)
        ET.SubElement(xml.find('asset'),'mesh',name='novel',
            vertex=vec([v for z in (-.08,.08) for x,y in poly for v in (x,y,z)]))
        g.set('mesh','novel')
    obstacle=ET.SubElement(w,'body',name='crossing',pos='0 0 .11')
    for a in 'xy':
        ET.SubElement(obstacle,'joint',name='obs'+a,type='slide',
            axis='1 0 0' if a=='x' else '0 1 0',armature='100')
    ET.SubElement(obstacle,'geom',name='hazard',type='sphere',size='.05',
                  mass='1',rgba='1 .15 .05 1')

class Free(c.Room):
    touch=fast_touch
    def __init__(self,cfg):
        self.depth=0.
        Kitchen.__init__(self,cfg,build=build)
        self.cfg=cfg
        self.cargo.append(self.m.geom('handle').id)
        self.goal[1]=c.HOME
        self.obstacle(1.6,0)
        for _ in range(60):self.drive()
    def obstacle(self,x,y):
        for a,v in zip('xy',(x,y)):
            j=self.d.joint('obs'+a)
            j.qpos[0]=v
            j.qvel[0]=0
    def drive(self):
        self.d.qfrc_applied[2]=self.d.qfrc_bias[2]+self.rail_mass*(
            2400*(self.depth-self.d.qpos[2])-95*self.d.qvel[2])
        super().drive()

def bounds(r,i):
    # World-space collision envelope, including mesh principal-axis rotation.
    g=r.cargo[i]
    typ=r.m.geom_type[g]
    sz=r.m.geom_size[g]
    rot=r.d.geom_xmat[g].reshape(3,3)
    p=r.d.geom_xpos[g]
    if typ==mj.mjtGeom.mjGEOM_MESH:
        m=r.m.mesh(r.m.geom_dataid[g])
        a,n=int(m.vertadr[0]),int(m.vertnum[0])
        v=r.m.mesh_vert[a:a+n]@rot.T+p
        return v.min(0),v.max(0)
    if typ==mj.mjtGeom.mjGEOM_CYLINDER:
        h=sz[0]*np.linalg.norm(rot[:,:2],axis=1)+sz[1]*abs(rot[:,2])
    elif typ==mj.mjtGeom.mjGEOM_BOX:h=abs(rot)@sz
    else:raise ValueError('unsupported geometry')
    return p-h,p+h

def ease(x):
    x=min(1,max(0,x))
    return x*x*(3-2*x)

class Transfer(c.Carry):
    def __init__(self,r,item,dst,xy=None,cross=False):
        lo,hi=bounds(r,item)
        center=(hi+lo)/2
        self.size=hi-lo
        if not np.all((self.size>=[.14,.145,.145])&(self.size<=[.21,.175,.175])):
            raise ValueError('outside bimanual grasp envelope')
        super().__init__(r,item,float(center[1]),dst)
        self.x0=r.depth
        self.pickx=float(center[0])
        self.x=.594
        if xy is not None:
            self.x,self.to=xy
            if not (.53<=self.x<=.65 and -1.39<=self.to<=.47):
                raise ValueError('outside surface')
            if any(abs(self.to-r.xyz(j)[1])<.30 for j in range(3) if j!=item):
                raise ValueError('occupied landing zone')
            if any(abs(self.to-y)<.29 for y in c.BINS[:2]):
                raise ValueError('use dedicated tray command')
            if self.x>.63 and abs(self.to-r.d.body('menu').xpos[1])<.24:
                raise ValueError('menu board clearance')
        for k,(end,l,y,z,label) in enumerate(self.phases):
            if k>=6:y=self.to
            if k in (2,3,4):z+=float(center[2]+.155-self.source_level)
            self.phases[k]=(end,l,y,z,label)
        self.cross=cross
        self.wait=0
        self.hits=0
        self.oy=(self.src+self.to)/2
        if cross and abs(self.to-self.src)<.65:raise ValueError('short crossing corridor')
    def observe(self,t):
        # Simulator fixture or local external XY feed. Only the obstacle is driven.
        r=self.r
        if self.cross:
            r.obstacle(min(1.6,.594+abs(t-1080)*.008),self.oy)
        if getattr(r,'feed',None):
            for _ in range(8):
                try:msg=r.feed.recv(512)
                except BlockingIOError:break
                x,y=map(float,msg.split())
                if not (0<=x<=2 and -2<=y<=2):raise ValueError('invalid XY observation')
                r.obstacle(x,y)
        x,y=(float(r.d.joint('obs'+a).qpos[0]) for a in 'xy')
        return (.10<x<1.03 and min(r.goal[0],self.to)-.25<y<max(r.goal[0],self.to)+.25)
    def tick(self):
        r=self.r
        t=self.i+1
        blocked=self.observe(t+self.wait)
        if blocked and 1081<=t<=1560:
            if self.wait>=90:raise RuntimeError('blocked corridor: simulation halted')
            self.wait+=1
            self.i-=1
            t-=1
        elif blocked and 1560<t<=2070:
            raise RuntimeError('occupied release zone: simulation halted')
        r.depth=self.x0+(self.pickx-.594-self.x0)*ease(t/245)+(self.x-self.pickx)*ease((t-1080)/480)
        super().tick()
        if (r.d.contact.geom==r.m.geom('hazard').id).any():
            self.hits+=1
            raise RuntimeError('obstacle contact: simulation halted')
    def result(self):
        out=super().result()
        xyz=self.r.xyz(self.item)
        err=math.hypot(xyz[0]-self.x,xyz[1]-self.to)
        out.update(target=[self.x,self.to],size_mm=np.round(self.size*1000,2).tolist(),
                   err=round(err*1000,3),wait_ticks=self.wait,hits=self.hits,
                   clutter_mm=round(self.incidental*1000,2))
        out['ok']=bool(self.i+self.wait==2400 and self.i>=2290 and self.both and self.min_z>.215 and err<.028
            and abs(xyz[2]+.155-self.level)<.009 and not self.r.touch(self.item)
            and self.incidental<.008 and self.drift<.008 and not self.hits)
        return out

class Scene(Render):
    def __init__(self,proc,ring,cfg):
        self.proc,self.ring=proc,ring
        self.r=Free(cfg)
        self.cam=View(self.r)

def actions(r,args):
    if args.task in ('open','store'):
        yield c.Pull(r)
        if args.task=='store':
            order=[args.item]+[i for i in range(3) if i!=args.item]
            for item,dst in zip(order,(2,0,1)):
                yield Transfer(r,item,dst)
    else:
        yield Transfer(r,args.item,args.tray,args.xy,args.cross)

def run(args):
    root=Path(args.out)
    if args.task=='place' and args.xy is None:raise ValueError('place requires --xy')
    if args.task!='place' and args.xy:raise ValueError('coordinates require place')
    if args.cross and args.task not in ('place','tray'):raise ValueError('crossing requires a transfer')
    cfg=c.spec(args.seed)
    cfg['novel']=args.novel
    if args.polygon:
        data=np.array(json.loads(Path(args.polygon).read_text()),dtype=float)
        if data.ndim!=2 or data.shape[1]!=2 or not 3<=len(data)<=64 or not np.isfinite(data).all():
            raise ValueError('expected 3..64 finite XY vertices')
        if abs(data).max()>.11 or np.linalg.matrix_rank(data-data[0])<2:raise ValueError('invalid hull')
        cfg.update(novel=True,polygon=data.tolist())
    if args.live and (args.cross or args.task not in ('place','tray')):raise ValueError('live requires a single transfer')
    root.mkdir()
    (root/'scene.json').write_text(json.dumps(cfg))
    (root/'config.json').write_text(json.dumps(vars(args)))
    r=Free(cfg)
    if args.live:
        r.feed=socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM)
        r.feed.bind(str(root/'hazard.sock'))
        r.feed.setblocking(False)
    history=[]
    def episode(proc=None,pool=None,view=None):
        for idx,a in enumerate(actions(r,args)):
            tr=f'{idx}-G'
            if proc:
                exp,prompts,label=commands(a)
                if args.xy:label='XY '+str(args.xy)
                res,_=stream(root,tr,'G',r,a,proc,pool,view,lambda *x:None,
                          lambda:False,label,exp,prompts)
                from PIL import Image
                Image.fromarray(pool.submit(view.capture,r.d.qpos.copy()).result()).save(root/(tr+'.png'))
            else:
                for _ in range(2400):a.tick()
                res=a.result()
            res.update(trial=tr,opening_mm=round(1000*r.opening,2))
            if args.xy:res['dst']='xy'
            history.append(res)
            (root/'steps.json').write_text(json.dumps(history,indent=2,ensure_ascii=False))
            print(res,flush=True)
            if not res['ok']:return False
        return True
    if args.physics:return episode()
    os.environ['ACTION_HEAD']='1'
    with tempfile.TemporaryDirectory(dir='/dev/shm') as d,ThreadPoolExecutor(max_workers=1) as pool:
        path=Path(d)/'frames'
        ring=np.memmap(path,mode='w+',dtype=np.uint8,shape=(16,540,800,3))
        proc=Process(root,path)
        try:
            proc.send('map')
            if proc.recv()!='mapped 8':raise RuntimeError('mapping failed')
            proc.depth=8
            view=pool.submit(Scene,proc,ring,cfg).result()
            try:
                pool.submit(view.capture,r.d.qpos.copy()).result()
                ok=episode(proc,pool,view)
            finally:pool.submit(view.cam.close).result()
            proc.close()
            return ok
        finally:
            if proc.p.poll() is None:proc.p.terminate();proc.p.wait(timeout=10)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out')
    p.add_argument('task',choices=['open','store','place','tray'])
    p.add_argument('--item',type=int,choices=range(3),default=2)
    p.add_argument('--tray',type=int,choices=range(2),default=0)
    p.add_argument('--seed',type=int,default=1)
    p.add_argument('--xy',type=float,nargs=2)
    p.add_argument('--polygon')
    for flag in ('live','physics','novel','cross'):p.add_argument('--'+flag,action='store_true')
    sys.exit(0 if run(p.parse_args()) else 3)
