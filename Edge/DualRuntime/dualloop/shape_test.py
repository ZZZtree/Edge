from .shape_scene import create,score
from .shape_depth import propose,choose
from .rgbd_rig import scan_pose,frames
from .dual_offset import DATA,adapt,np
from .bimanual import execute,compile_plan
import json,sys,copy,time

def motion(w,obs,center=False,active=(0,1)):
    w.path,offsets,turns,picks=choose(obs,center)
    for j in range(2):
        if j not in active:
            offsets[j]=[0.,0.]
            turns[j]=0.
    adapt(w,offsets,[(a,np.subtract(p['xy'],off)) for a,p,off in zip(turns,picks,offsets)])
    return turns

def both():
    # Synchronised arms; IDs denote slots only. The actual finger commands are selected by shape.
    from .bimanual import arm_batch
    return [arm_batch(['left','right'],[0,1])]

def trial(base,n,compare):
    w,layout=create(n)
    scan_pose(w)
    angle=[30,45,60,90][(n//2)%4]
    wrist,head=frames(w,[angle],(n%5-2)*4,(n%3-1)*7)
    views=[head[angle],*wrist]
    row=dict(seed=n,angle=angle,metrics={},execution={})
    for k in (1,2,3):
        t=time.monotonic()
        try:
            obs=propose(views[:k])
            row['metrics'][k]=dict(ms=round((time.monotonic()-t)*1000,1),errors=score(w,layout,obs))
            if k==3:row['objects']=obs
        except ValueError as e:row['metrics'][k]=dict(error=str(e))
    scan_pose(w,True)
    start=copy.copy(w.d);cmd=w.cmd.copy();tail=w.tail[-210:]
    if 'objects' in row:
        for center in ([True,False] if compare else [False]):
            w.d=copy.copy(start);w.cmd=cmd.copy();w.ticks=0;w.monitor=None
            w.events=[];w.tail=tail.copy();w.snapshots=[]
            mode='center' if center else 'profile'
            path=base/(str(n)+'_'+mode);path.mkdir()
            result=dict(ok=False)
            try:
                if '--preview' in sys.argv and not center:
                    from .shape_preview import preview
                    result['attempts']=[]
                    result['turns']=preview(w,obs,both(),path,result['attempts'])
                else:result['turns']=motion(w,obs,center)
                execute(w,both(),path)
                result['ok']=True
            except (ValueError,RuntimeError) as e:result['reason']=str(e)
            result.update(status=w.status(),events=w.events)
            np.savez_compressed(path/'replay.npz',q=np.array(w.snapshots))
            row['execution'][mode]=result
    print(n,row['metrics'][3].get('error'),[(k,v.get('reason','ok')) for k,v in row['execution'].items()],flush=True)
    with (base/'rows.jsonl').open('a') as f: print(json.dumps(row),file=f)

if __name__=='__main__':
    base=DATA/sys.argv[1];base.mkdir()
    for n in range(int(sys.argv[2]),int(sys.argv[3])):trial(base,n,'--compare' in sys.argv)
