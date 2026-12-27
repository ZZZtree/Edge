"""Two independent DAG branches. Forward RGB residual and backward regrasp feasibility."""
from .bidir_probe import *
from .actor_chain_motion import path
from .color_perception import F,mask,Detection
from dataclasses import replace
def estimate(im,prior,dst,forward):
    raw=detect(im,partial=True)[prior['hue']]
    if not raw:raw=recover(im,prior,dst)
    if len(raw)!=1:return None,0
    o=raw[0]
    if not forward:return o,0
    n,labels,stats,_=cv2.connectedComponentsWithStats(mask(im,o.hue))
    points=[]
    for i in range(1,n):
        if stats[i,4]<550:continue
        v,u=np.where(labels==i)
        t=(v-300)/F;h=527.04-np.clip(prior['diameter']/2,15,23)
        x=25.43+h*(1-t)/(1+t)
        y=(480-u)*np.sqrt(2)*h/(F*(1+t))-.1
        cloud=np.column_stack([x,y])
        (cx,cy),dims,_=cv2.minAreaRect(cloud.astype('float32'))
        if np.hypot(cx-dst[0],cy-dst[1])>75 or not 55<max(dims)<215:continue
        vec=np.linalg.eigh(np.cov(cloud.T))[1][:,-1]
        angle=(np.rad2deg(np.arctan2(-vec[0],vec[1]))+90)%180-90
        points.append((cx,cy,angle))
    if len(points)!=1:return o,0
    x,y,angle=points[0]
    return Detection(o.hue,x,y,prior['length'],prior['diameter'],o.row),float(np.clip(angle,-18,18))

def run(job):
    seed,mode=job
    dest=base/f'{seed}_A{mode}.json'
    if dest.exists():return
    cool();w,specs=init(seed);rig=ColorRig(w);net=Actor(ROOT)
    lease=LeaseManager();graph={};last={};child={}
    for i,(j,dst) in enumerate(tasks):
        graph[i]=[last[j]] if j in last else []
        if j in last:child[last[j]]=i
        last[j]=i
    results=[];done=set();start=time.monotonic()
    try:
        for i in TopologicalSorter(graph).static_order():
            j,dst=tasks[i];item=items[j]
            r=dict(i=i,status='blocked',labels=[],checks=[]);results.append(r)
            if not done.issuperset(graph[i]):continue
            im=rig.snap()[0];yaw=0
            if graph[i]:
                p=graph[i][0];expected=tasks[p][1]
                o,yaw=estimate(im,results[p]['obs'],expected,mode&1)
                if o:r.update(delta=[o.x-expected[0],o.y-expected[1]],yaw=yaw)
            else:
                v=detect(im,partial=True)[['orange','green'][j]]
                o=v[0] if len(v)==1 else None
            if o is None:r.update(status='vision');continue
            r['obs']=vars(o);plans=net.generate(vars(o))[0]
            assert lease.acquire_all(str(i),('left','shared'))[0]
            try:
                selected=None
                for k,a in enumerate(plans):
                    aim=dst;look=(mode&2 and i in child)
                    if selected and look:
                        a=selected[0]
                        aim=(dst[0]+(31 if j==0 else 0),dst[1]+(17 if j==0 else 32))
                    after=[]
                    def capture(z):
                        rig.rr.update_scene(z.d,camera='view2')
                        after.append(rig.rr.render().copy())
                    before=w.d.qpos.copy()
                    b=trial(w,o,a,item=item,dst=dst,aim=aim,yaw=yaw,observe=capture if look else None)
                    assert np.array_equal(before,w.d.qpos)
                    r['labels'].append('ok' if accepted(b) else 'contact' if b['ok'] else b['label'])
                    if not accepted(b):continue
                    if not look:selected=(a,aim);break
                    nxt,theta=estimate(after[0],vars(o),dst,mode&1)
                    feasible=False
                    if nxt:
                        for cand in net.generate(vars(nxt))[0]:
                            try:path(model()[0],nxt,cand,theta)
                            except (RuntimeError,ValueError):continue
                            feasible=True;break
                    r['checks'].append(dict(next=child[i],aim=aim,visible=bool(nxt),reachable=feasible))
                    if selected is None or feasible:selected=(a,aim)
                    if feasible:break
                if selected:
                    a,aim=selected
                    z=trial(w,o,a,item=item,dst=dst,aim=aim,yaw=yaw,live=True)
                    r.update(status='done' if accepted(z) else 'execution',err=z.get('err'),aim=aim)
                    if accepted(z):done.add(i)
                    else:break
                else:r.update(status='preview')
            finally:lease.release(str(i),confirm=True)
    finally:rig.rr.close()
    final=[float(np.linalg.norm(w.d.body(item).xpos[:2]*1000-tasks[2+j][1])) for j,item in enumerate(items)]
    row=dict(seed=seed,mode=mode,steps=results,specs=specs,final=final,complete=len(done)==4 and max(final)<=45,seconds=time.monotonic()-start)
    dest.write_text(json.dumps(row))
    print(seed,mode,len(done),row['complete'],flush=True)
if __name__=='__main__':
    jobs=[(s,(s+k)%4) for s in range(int(sys.argv[1]),int(sys.argv[2])) for k in range(4)]
    with ProcessPoolExecutor(8,mp_context=mp.get_context('spawn')) as pool:list(pool.map(run,jobs))
