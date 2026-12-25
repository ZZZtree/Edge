from crowded import *
def seeds():
    seen=set()
    for n in range(810,837):
        items,bins,i,a=sample(n)
        if i in seen:continue
        seen.add(i)
        yield n
def run(n,svc):
    items,bins,i,a=sample(n)
    b=World(items,bins,i)
    try:
        b.vision='raw';b.remember=True
        if svc:b.refine=svc.refine
        t=run_one(b,a,'new')
        return dict(n=n,i=i,a=a,ok=t['ok'],stage=t['stage'],time=t['sec'],views=t.get('obs',{}).get('neural_views'),reasons=[x['reason'] for x in t['trace']])
    finally:b.close()
if __name__=='__main__':
    if sys.argv[1]=='live':
        from pose_service import Service
        svc=Service()
        try:
            for n in seeds():print(json.dumps(run(n,svc),ensure_ascii=False),flush=True)
        finally:svc.queue.close()
    else:
        for n in seeds():print(json.dumps(run(n,None),ensure_ascii=False),flush=True)
