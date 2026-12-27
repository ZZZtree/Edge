from .rgbd_eval import setup,scan_pose,frames,measure,plan,np,adapt,compile_plan,execute,DATA,json,sys
from scipy.spatial.transform import Rotation
def run(base,n):
    w=setup(n,'compound' if '--compound' in sys.argv else True,60)
    scan_pose(w)
    rng=np.random.default_rng(n+1400)
    a,y,r=rng.uniform([28,-12,-15],[64,12,15])
    wrist,head=frames(w,[a],y,r)
    truth=w.d.xpos[w.body].copy()*1000
    views=[]
    for im,z,p,R,f in [head[a],*wrist]:
        noise=z+rng.normal(0,.0006,z.shape)
        noise[rng.random(z.shape)<.04]=0
        views.append((im,noise,p,R,f))
    scan_pose(w,True)
    for bias in [2,0]:
        v=views.copy()
        im,z,p,R,f=v[0]
        v[0]=(im,z,p,Rotation.from_euler('z',bias,degrees=True).as_matrix()@R,f)
        row=dict(seed=n,pitch=a,yaw=y,roll=r,bias=bias)
        try:
            obs=measure(v)
            row['error_mm']=np.linalg.norm(np.array([o['xy'] for o in obs])-truth[:,:2],axis=1).round(2).tolist()
            row['obs']=obs
            if not bias and '--locate' not in sys.argv:
                w.path,offsets,labels=plan(obs)
                adapt(w,offsets)
                if len(set(labels))<2:raise ValueError('ambiguous_pair')
                steps=compile_plan('左蓝盒右绿罐' if labels[0]=='盒' else '左绿罐右蓝盒','左'+labels[0]+'并右'+labels[1],'两件都拿起来')
                folder=base/str(n)
                folder.mkdir()
                execute(w,steps,folder)
                row['lift']=True
        except (RuntimeError,ValueError) as e:
            row['reason']=str(e)
        row['status']=w.status()
        print(n,round(a,1),bias,row.get('error_mm'),row.get('reason','OK'),flush=True)
        with (base/'records.jsonl').open('a') as out:print(json.dumps(row),file=out)
if __name__=='__main__':
    base=DATA/sys.argv[1];base.mkdir()
    start=int(sys.argv[2]) if len(sys.argv)>2 else 800
    for n in range(start,start+6):run(base,n)
