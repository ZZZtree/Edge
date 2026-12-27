from cup_sim import Sim,np,cv2
from mix import Session
from net import Runtime,Vision,ThreadPoolExecutor
from eh import BASE
from voice import Synth
from time import monotonic as now,sleep
import json
cv2.setNumThreads(1)
cfg=[(16,'edf',1),(32,'edf',1),(64,'edf',1),(512,'edf',1),(32,'fifo',1),(32,'priority',1),(32,'edf',0)]
def run(n,s,v):
    synth=Synth()
    pcm=synth.pcm('小助手，开始跟随')
    im=s.snap([440,-320])[0]
    print('warm',v.detect(im)[:2],len(pcm));n.ask('现在在做什么')
    xys=[[440+26*np.sin(i*.12),-320+18*np.sin(i*.12)] for i in range(36)]
    for rnd in range(3):
        for idx in [range(7),reversed(range(7)),[3,6,1,5,0,4,2]][rnd]:
            config=cfg[idx];n.configure(*config)
            s.w.cmd[:]=s.w.home;s.w.reset()
            g=Session(s);g.route('协作演示')
            a=n.stats();r=dict(cfg=config,rnd=rnd,vis=[],audio=[],q=[],cmd=[],err=[],asr=[],answers=[])
            t=now()+.06
            def wait(x):sleep(max(0,t+x-now()))
            def audio():
                for k in range(0,len(pcm),1280):
                    due=k/32000;wait(due)
                    x=n.audio(pcm[k:k+1280])
                    if x:r['asr'].append(x)
                    r['audio'].append(round((now()-t-due)*1000,2))
                z=n.audio(b'')
                if z:r['asr'].append(z)
            def talk():
                wait(.3)
                synth.stream('我正在跟随桌面上的目标',lambda b:sleep(len(b)/(2*synth.rate)))
            def language():
                for i,txt in enumerate(['现在正在做什么呢','动作太快，放缓些','把手挪得离杯子近一些']):
                    wait(.08+.7*i)
                    t0=now();ans=n.ask(txt+'。当前观测：右侧目标持续可见，右臂跟随，左臂有独立动作。')
                    r['answers'].append(ans);r['q'].append(round((now()-t0)*1000,2))
            frame=[im]
            def vision():
                for i in range(24):
                    wait(i*.1);v.detect(frame[0]);r['vis'].append(round((now()-t-i*.1)*1000,2))
            with ThreadPoolExecutor(4) as pool:
                jobs=[pool.submit(f) for f in (vision,audio,language,talk)]
                wait(0)
                for i,xy in enumerate(xys):
                    start=now()
                    head=s.snap(xy)[0];frame[0]=head
                    g.step(n.track(lambda:g.tracker.read(head)))
                    r['cmd'].append(round((now()-start)*1000,2))
                    if i>=12:r['err'].append(round(float(np.linalg.norm(s.actual()[:2]-xy+[0,g.p.gap])),2))
                for j in jobs:j.result()
            b=n.stats();r['stats']=[b[i]-a[i] for i in (0,1,2,3,6)]+[b[7]]
            r['duration']=round(now()-t,3)
            print('RUN',rnd,config,r['stats'],r['answers'],r['asr'],np.round([np.percentile(r[k],95) for k in ['vis','audio','q','cmd']],1))
            with (BASE/'trial.jsonl').open('a') as f:print(json.dumps(r,ensure_ascii=False),file=f)
if __name__=='__main__':
    n=Runtime();s=v=None
    try:
        s=Sim();v=Vision(n);run(n,s,v)
    finally:
        if v:v.close()
        if s:s.close()
        n.close()
