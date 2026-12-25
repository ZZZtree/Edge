from crowded import *
import cv2
cv2.setNumThreads(1)
def guard():
    for k in [0,8]:
        if int(Path('/sys/class/thermal/thermal_zone%d/temp'%k).read_text())>65000:raise SystemExit("thermal stop")
def test(n,policy,solo):
    guard()
    items,bins,i,a=sample(n)
    if solo:i,a=101,'抬升'
    b=World({i:items[i]} if solo else items,bins,i)
    b.vision='raw';b.remember=True;b.rig_policy=policy
    old=b.observe
    checks=[]
    def watch(d):
        guard();o=old(d)
        checks.append([((d.xpos[b.obj]-b.origin)*1000).round(1).tolist(),((np.array(o['xyz'])-b.anchor)*1000).round(1).tolist() if o else None,o and o.get('top_weight'),o and o['pixels']])
        return o
    b.observe=watch
    try:
        r=run_one(b,a,'union' if solo else 'new')
        print(json.dumps(dict(n=n,mode=policy,i=i,a=a,ok=r['ok'],stage=r['stage'],obs=r.get('obs'),reasons=[x['reason'] for x in r['trace']],checks=checks),ensure_ascii=False,default=float),flush=True)
    finally:b.close()
if __name__=='__main__':
    for n in map(int,sys.argv[1:]):
        for p in ['top','priority','original']:
            test(n,p,n==3);time.sleep(1)
