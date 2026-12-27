from .rod_trial import *
def trial(w,x,y,roll,z,miss=False):
    Z=build(w,x,y,roll)
    w.home[:,7:]=w.path[:,1570,7:]
    w.home[0,:7]=Z[15];w.home[1,:7]=mirror(Z[15])
    w.reset((x-435,0))
    travel(w,0,Z,150,0,900)
    fingers(w,0)
    travel(w,0,Z,0,90,700)
    gate(w,grip(w,0) and info(w)[1]>60 and not any(f[1] for f,_ in w.tail),'source')
    print('L',info(w),end=' ')
    travel(w,1,Z,150,z,350)
    if miss:
        for _ in range(600):w.step()
    else:fingers(w,1)
    print('LR',info(w),end=' ')
    gate(w,grip(w,0) and grip(w,1) and info(w)[1]>55,'receiver')
    w.events.append(dict(event='release',tick=w.ticks))
    fingers(w,0,False)
    q=w.cmd[0,:7].copy()
    for d in range(10,141,10):
        err,p=fit(w,target(w,1570,x,y+d,-120.55,roll),q)
        require(err<.45,'withdraw_ik')
        for t in np.linspace(0,1,36)[1:]:
            w.cmd[0,:7]=q+(p-q)*t
            w.step()
        q=p
    print('R',info(w),end=' ')
    for _ in range(500):w.step()
    print('end',info(w))
    gate(w,all(f==[0,3] and not any(t) for f,t in w.tail[-200:]) and info(w)[1]>50,'right_only')
if __name__=='__main__':
    for z in map(int,sys.argv[1:]):
        w=scene(390)
        print(z,end=' ')
        try:trial(w,435,145,0,z)
        except RuntimeError as e:print('failed',e,info(w))
