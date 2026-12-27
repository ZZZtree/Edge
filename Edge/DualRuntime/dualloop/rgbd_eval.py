"""Physical trials and oracle scoring. No ground truth enters rgbd_local."""
from .rgbd_rig import scan_pose,frames
from .rgbd_local import measure,plan
from .dual_offset import make,adapt,DATA,np,mj,Dual
from .bimanual import compile_plan,execute
import json,time,sys,copy

def setup(seed,novel=False,span=45):
    if not novel:return make('pair',seed,span)[0]
    rng=np.random.default_rng(seed)
    a,b=map(int,rng.permutation([5,103]))
    def resize(root):
        for i,key in zip(['left_item','object'],[a,b]):
            g=root.find("worldbody/body[@name='%s']/geom"%i)
            if key==5:
                g.set('size','0.016 %.6f %.6f'%(rng.uniform(.012,.020),rng.uniform(.038,.062)))
            else:
                g.set('type','capsule')
                g.set('size','%.6f %.6f'%(rng.uniform(.021,.027),rng.uniform(.028,.048)))
            if novel=='compound':
                # A T-block and spool are built from multiple contact geoms.
                body=root.find("worldbody/body[@name='%s']"%i)
                g.set('mass','.0028')
                if key==5:
                    g.set('size','.016 .015 .050')
                    bar=copy.deepcopy(g)
                    bar.set('pos','.042 0 0')
                    bar.set('size','.016 .030 .008')
                    bar.set('mass','.00076223')
                    body.append(bar)
                else:
                    g.set('type','cylinder')
                    g.set('size','.022 .055')
                    for sign in [-1,1]:
                        ring=copy.deepcopy(g)
                        ring.set('pos',f'{sign*.050} 0 0')
                        ring.set('size','.025 .005')
                        ring.set('mass','.000381115')
                        body.append(ring)
            g.set('rgba','%.3f %.3f %.3f 1'%tuple(rng.uniform(.20,.84,3)))
    w=Dual(DATA,b,left=a,customize=resize)
    w.reset(rng.integers(-span,span+1,(2,2)).tolist())
    return w

def trials(base,seed,novel,angles,act):
    w=setup(seed,novel)
    scan_pose(w)
    wrist,heads=frames(w,angles)
    truth=w.d.xpos[w.body].copy()*1000
    scan_pose(w,True)
    start=copy.copy(w.d)
    q=w.cmd.copy()
    for angle in angles:
        for fusion in (False,True):
            w.d=copy.copy(start)
            w.cmd=q.copy()
            w.monitor=None;w.events=[];w.tail=w.tail[:1];w.ticks=0;w.snapshots=[]
            key=f'{seed}-{angle}-{int(fusion)}'
            r=dict(seed=seed,novel=novel,angle=angle,three=fusion,truth=truth.tolist(),ok=None)
            try:
                t=time.monotonic()
                obs=measure([heads[angle]]+(wrist if fusion else []))
                r['ms']=round((time.monotonic()-t)*1000,2)
                r['measure']=obs
                r['error_mm']=np.linalg.norm(np.array([o['xy'] for o in obs])-truth[:,:2],axis=1).round(2).tolist()
                if angle in act and (fusion or angle==45):
                    r['ok']=False
                    w.path,offsets,labels=plan(obs)
                    adapt(w,offsets)
                    if len(set(labels))<2:raise ValueError('ambiguous_pair')
                    spec='左'+labels[0]+'右'+labels[1]
                    steps=compile_plan('左蓝盒右绿罐' if labels[0]=='盒' else '左绿罐右蓝盒',spec[:2]+'并'+spec[2:],'两件都拿起来')
                    folder=base/key;folder.mkdir()
                    execute(w,steps,folder)
                    r['ok']=True
            except (RuntimeError,ValueError) as e:r['reason']=str(e)
            r['status']=w.status()
            print(key,r.get('error_mm'),r['ok'],r.get('reason',''),flush=True)
            with (base/'records.jsonl').open('a') as f:print(json.dumps(r),file=f)
if __name__=='__main__':
    base=DATA/sys.argv[1];base.mkdir()
    for n in range(int(sys.argv[2]),int(sys.argv[3])):
        trials(base,n,n%2==1,[90,30,45,60],list(map(int,sys.argv[4:])))
