"""Simulation-only support-aware pick/place. Uses MuJoCo object poses."""
import os,json,sys,tempfile,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from pantry import Kitchen,Move,SLOTS,TOP,NAMES,np,mj
from contact import fast_touch
from goals import parse,plan,goal,apply,layout
from jstream import stream,Render,Process
from shapes import Mixed,sortplan
SORT="按形状分类"
Kitchen.touch=fast_touch
START=(None,2,0,1)
class Scene(Render):
    def __init__(self,proc,ring,initial,kind):
        from pantry_view import View
        self.r=kind(initial)
        self.cam=View(self.r)
        self.proc,self.ring=proc,ring

def sense(r):
    cols=[[] for _ in SLOTS]
    for i in range(3):
        x,y,z=r.xyz(i)
        slot=int(np.argmin(abs(np.array(SLOTS)-y)))
        if np.hypot(x-.594,y-SLOTS[slot])>=.025:raise ValueError("outside placement tolerance")
        if r.d.body(f"box{i}").xmat[8]<.9962:raise ValueError("tilt >5 deg")
        cols[slot].append((z,i))
    state=layout(tuple(tuple(i for _,i in sorted(c)) for c in cols))
    pairs={tuple(sorted(e)) for e in r.d.contact.geom.tolist()}
    for col in state:
        surface=TOP
        for k,i in enumerate(col):
            half=.08 if isinstance(r,Mixed) else r.m.geom(f'pack{i}').size[2]
            if abs(r.xyz(i)[2]-surface-half)>=.005:raise ValueError("wrong height")
            if k:
                a,b=r.cargo[col[k-1]],r.cargo[i]
                if tuple(sorted((a,b))) not in pairs:raise ValueError('no load-bearing contact')
                if np.linalg.norm(r.xyz(i)[:2]-r.xyz(col[k-1])[:2])>=.025:raise ValueError("off center")
            surface+=2*half
    return state

class Place(Move):
    def __init__(self,r,state,job):
        super().__init__(r,job)
        self.target=apply(state,self.src,self.dst)
        height=lambda col:sum(2*r.m.geom(f'pack{i}').size[2] for i in col)
        pick=height(state[self.src][:-1])
        put=height(state[self.dst])
        self.h=put
        if put>0:put+=.011
        travel=.336
        if max(pick,put)>travel or travel>r.m.joint('rise').range[1]:
            raise ValueError('rail limit')
        for i,(n,l,y,z,phase) in enumerate(self.phases):
            if isinstance(r,Mixed) and i in (8,9):n-=120
            if pick>0 and i in (3,4):l=12
            # Keep the open hands above the upper layer during lateral approach.
            if i==1 and pick>0:z=travel
            z=pick if i in (2,3,4) else put if i in (7,8) else travel if i in (5,6,9,10) else z
            self.phases[i]=n,l,y,z,phase
        self.stable=0
    def tick(self):
        super().tick()
        if self.i>2300:
            if self.i==2301:self.last=np.stack([self.r.xyz(i) for i in range(3)])
            p=np.stack([self.r.xyz(i) for i in range(3)])
            if np.linalg.norm(p-self.last,axis=1).max()<.001 and not self.r.touch(self.item):
                self.stable+=1
    def result(self):
        out=super().result()
        try:actual=sense(self.r)
        except ValueError as e:out['reason']=str(e);actual=None
        out.update(expected=self.target,observed=actual,stable_ticks=self.stable,layer_mm=round(1000*self.h,2))
        out['ok']=bool(self.i==2400 and self.both and self.min_z>max(.18,self.h+.015)
            and self.incidental<.005 and self.drift<.005 and out['release'] and actual==self.target and self.stable==100)
        return out

def execute(root,commands,proc=None,pool=None,view=None):
    r=(Mixed if commands==[SORT] else Kitchen)(START)
    for _ in range(80):r.drive()
    history=[]
    if proc and os.environ.get("V23_WARM","1")=="1":
        start=time.monotonic()
        pool.submit(view.capture,r.d.qpos.copy()).result()
        (root/'warmup_ms.txt').write_text(str(1000*(time.monotonic()-start)))

    for cmd in commands:
        target=None if cmd==SORT else parse(cmd)
        for _ in range(10):
            t=time.monotonic()
            state=sense(r)
            if cmd==SORT:
                path,seen=sortplan(state,r.dest)
                if not path:break
            else:
                if goal(state,target):break
                path,seen=plan(state,target)
            act=Place(r,state,path[0])
            plan_ms=(time.monotonic()-t)*1000
            tr=f'{len(history)}-G'
            event={}
            def instructions():
                left=act.src<2;go_left=act.dst<act.src
                expected=('A' if left else 'B')+('A' if go_left else 'B')+'A'
                prompts=[f"从{'左' if left else '右'}侧取物。",f"下一步向{'左' if go_left else '右'}侧移动。","到达目标位置后放下物品并松开。"]
                return expected,prompts,cmd
            def revise():
                nonlocal target,cmd,path
                if history or cmd==SORT:return
                replacement=os.environ.get("V23_CHANGE")
                if not replacement:return
                begin=time.monotonic()
                new_goal=parse(replacement)
                new_path,visited=plan(state,new_goal)
                event.update(tick=700,version=1,previous=cmd,discarded=path,new=new_path,visited=visited)
                target=new_goal;cmd=replacement
                if new_path and new_path[0][:2]==path[0][:2]:
                    revised=Place(r,state,new_path[0])
                    # The active grip is unchanged. Keep its original measurement history.
                    act.phases[5:]=revised.phases[5:]
                    act.target,act.dst,act.h=revised.target,revised.dst,revised.h
                    path=new_path
                    event['action']='redirect'
                else:
                    # Complete this grip, observe the settled scene, and replan.
                    event['action']='finish_current_then_replan'
                    path=path[:1]
                event['replan_ms']=(time.monotonic()-begin)*1000
                if event['action']=='redirect':return instructions()
            if proc:
                expected,prompts,_label=instructions()
                res,_=stream(root,tr,'G',r,act,proc,pool,view,lambda *x:None,lambda:False,cmd,expected,prompts,revise)
                from PIL import Image
                im=pool.submit(view.capture,r.d.qpos.copy()).result()
                Image.fromarray(im).save(root/(tr+'.png'))
            else:
                for tick in range(1,2401):
                    if tick==700:revise()
                    act.tick()
                res=act.result()
            res.update(event=event,policy='G',stream_mode=os.environ.get('STREAM'),command=cmd,plan_ms=plan_ms,visited=seen,plan=path,initial=state)
            history.append(res)
            (root/'steps.json').write_text(json.dumps(history,ensure_ascii=False,indent=1))
            print(res,flush=True)
            if not res['ok']:return False
        else:raise RuntimeError('planning bound')
    return True

def run(root,commands):
    if os.getenv("V23_CHANGE"):
        if commands==[SORT]:raise ValueError("stack goals only")
        parse(os.environ['V23_CHANGE'])
    root.mkdir()
    if commands!=[SORT]:
        for cmd in commands:parse(cmd)
    if os.getenv('DRY'):return execute(root,commands)
    os.environ['ACTION_HEAD']='1'
    with tempfile.TemporaryDirectory(dir='/dev/shm') as d,ThreadPoolExecutor(max_workers=1) as pool:
        path=Path(d)/'frames'
        ring=np.memmap(path,mode='w+',dtype=np.uint8,shape=(16,540,800,3))
        proc=Process(root,path)
        try:
            proc.send('map')
            if proc.recv()!='mapped 8':raise RuntimeError('mapping failed')
            proc.depth=8
            view=pool.submit(Scene,proc,ring,START,Mixed if commands==[SORT] else Kitchen).result()
            try:ok=execute(root,commands,proc,pool,view)
            finally:pool.submit(view.cam.close).result()
            proc.close()
            return ok
        finally:
            if proc.p.poll() is None:proc.p.terminate();proc.p.wait(timeout=10)
if __name__=='__main__':
    sys.exit(0 if run(Path(sys.argv[1]),sys.argv[2:] or ['从下到上茶叶、咖啡、麦片']) else 3)
