from cup_sim import Sim,np,time,cv2
from mix import Session
from eh import Native,cases,BASE
from voice import Synth
from concurrent.futures import ThreadPoolExecutor
import json
def run(n):
    synth=Synth()
    sounds=['小助手开始跟随','小助手慢一点','小助手快一点','小助手暂停','小助手停止','小助手继续','小助手靠近一点','小助手状态']
    clips=[synth.pcm(x) for x in sounds]
    def speech():
        for x,b in zip(sounds,clips):
            a=''.join(n.audio(b[k:k+1280]) for k in range(0,len(b),1280))+n.audio(b'')
            print('speech',x,a)
    def think():
        for i,x in enumerate(cases):
            print('ask',x,n.ask(x,'PAUSED' if i==5 else 'RUNNING'))
    rows=[]
    with ThreadPoolExecutor(2) as pool:
        for shape in ('cup','box','can'):
            s=Sim(shape)
            try:
                g=Session(s);g.route('协作演示')
                if shape=='cup':fs=[pool.submit(speech),pool.submit(think)]
                errs=[];ms=[]
                for i in range(92):
                    pos=np.array([440+26*np.sin(i*.07),-320+22*np.sin(i*.09)])
                    frame=s.snap(pos)[0]
                    if i==0:cv2.imwrite(str(BASE/(shape+'.jpg')),frame[:,:,::-1])
                    if 24<=i<29:frame=np.zeros_like(frame)
                    # same initial screen selection across templates; no pose access
                    t=time.monotonic()
                    xy=n.track(lambda:g.tracker.read(frame,(709,317) if shape!='cup' and i==0 else None))
                    ms.append((time.monotonic()-t)*1000)
                    if xy is not None:errs.append(float(np.linalg.norm(xy-pos)))
                    if i==43:g.route('暂停')
                    if i==48:g.route('继续')
                    old=s.w.cmd.copy()
                    g.step(xy)
                    if 24<=i<29 or 43<=i<48:assert np.array_equal(s.w.cmd,old)
                    rows.append([shape,i,g.p.state,g.left,xy.tolist() if xy is not None else None,s.actual().tolist(),ms[-1],s.w.d.body('l_arm_link7').xpos[2]*1000])
                print('sequence',shape,g.p.state,g.log,len(errs),np.median(errs),np.percentile(ms,[50,95]))
            finally:s.close()
        for f in fs:f.result()
    (BASE/'mixed.json').write_text(json.dumps(rows))
    print('pool',n.stats())
if __name__=='__main__':
    n=Native()
    try:run(n)
    finally:n.close()
