from crowded import *
from pose_service import Service
import torch
def bench(n,svc):
    old=CAT.copy()
    if n>=540:
        for j,(name,w,h,color) in old.items():
            CAT[j]=(name,round(.80*w),round(.87*h),color)
            sizes[j]=CAT[j][1:3]
    objs,bins,i,a=sample(n)
    b=World(objs,bins,i)
    try:
        def metrics(o):
            if not o:return None
            return [round(float(np.linalg.norm(np.array(o['xyz'])-b.d.xpos[b.obj])*1000),2),round(abs((o['yaw']-objs[i][2]+90)%180-90),2)]
        r=dict(n=n,i=i,a=a,angle=objs[i][2])
        b.vision='marked'
        r['marked']=metrics(detect(b.capture(b.d),b.seed,.255,True))
        b.vision='raw'
        t=time.monotonic();f=b.capture(b.d);o=detect(f,b.seed,.255,True)
        r.update(raw=metrics(o),capture_ms=round((time.monotonic()-t)*1000,2))
        js=sorted([j for j,m in enumerate(f.masks) if np.count_nonzero(m)>=70],key=lambda j:-np.count_nonzero(f.masks[j]))
        preds=[]
        for j in js[:2]:
            t=time.monotonic()
            try:y=svc.request(f,j)
            except RuntimeError as e:
                r['error']=str(e)[-600:];continue
            dt=(time.monotonic()-t)*1000
            preds.append(y)
            if len(preds)==1:
                r.update(f2g=metrics(y),ms=round(dt,2),cam=j)
                t=time.monotonic();assert svc.request(f,j) is y
                r['reuse_ms']=(time.monotonic()-t)*1000
                if n%9==0:
                    t=time.monotonic();s=svc.request(f,j,True)
                    r.update(points=s['points'],shape_ms=round((time.monotonic()-t)*1000,2))
        if preds and o:
            v=np.array(o['xyz'])
            good=[p['xyz'] for p in preds if np.linalg.norm(np.subtract(p['xyz'],v))<.025]
            fused=dict(o,xyz=np.mean([v]+good,axis=0).tolist())
            r.update(fused=metrics(fused),accepted=len(good),xyz=fused['xyz'],views=len(preds))
        return r
    finally:
        b.close();CAT.update(old)
        for j in old:sizes[j]=CAT[j][1:3]
if __name__=='__main__':
    svc=Service()
    try:
        for n in [0]+list(range(270,297))+list(range(540,567)):
            print(json.dumps(bench(n,svc),ensure_ascii=False),flush=True)
        print('calls',svc.calls,'peak',torch.cuda.max_memory_allocated()/2**20,file=sys.stderr)
    finally:svc.queue.close()
