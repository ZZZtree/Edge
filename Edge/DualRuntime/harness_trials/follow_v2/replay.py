from voice import Synth,Voice
from eh import Native
from cup_sim import Sim,np,cv2
from mix import Session
from control import Control
import threading,time,queue
from pathlib import Path
n=Native();s=Sim('box');g=Session(s)
ctl=Control(n,g,print,lambda _:None)
try:
    syn=Synth()
    # replay recorded-in-memory audio, do not open the microphone or playback device
    v=Voice.__new__(Voice);v.n=n;v.enabled=threading.Event();v.enabled.set()
    v.out=None;v.epoch=0;v.send=ctl.submit;v.notify=print
    b=syn.pcm('小助手，开始跟随')
    sent=[]
    def sink(buf):
        sent.append(len(buf));time.sleep(len(buf)/(2*syn.rate))
    def reply():syn.stream('正在为您检查桌面上的目标和当前任务进度',sink,lambda:v.epoch!=0)
    t=threading.Thread(target=reply);t.start()
    for i in range(0,len(b),1280):
        v.feed(b[i:i+1280])
    n.audio(b'')
    t.join()
    ctl.poll()
    print('barge',sum(sent)/(2*syn.rate),v.epoch,g.p.state)
    assert v.epoch and g.p.state=='SEARCH'
    ctl.submit('右手跟随同时左手抬起然后回位');ctl.poll()
    ctl.work.result(timeout=20);ctl.poll()
    assert g.active
    writer=cv2.VideoWriter(str(Path(__file__).parent/'duplex.avi'),cv2.VideoWriter_fourcc(*'MJPG'),12,(960,664))
    for i in range(97):
        xy=[440+28*np.sin(i*.072),-320+25*np.sin(i*.092)]
        im=s.snap(xy)[0].copy()
        if 28<=i<35:im[:]=0
        if i in (55,62):ctl.submit('暂停' if i==55 else '继续')
        guess=n.track(lambda:g.tracker.read(im,(709,317) if i==0 else None))
        ctl.poll();g.step(guess)
        frame=cv2.copyMakeBorder(im[:,:,::-1],0,64,0,0,cv2.BORDER_CONSTANT,value=(34,26,16))
        cv2.putText(frame,f'EDGE   /   {i:03d}      RIGHT   {g.p.state}       LEFT   {g.left or "idle"}      DAG   {len(g.log)}/4',(25,640),0,.8,(245,215,135),2)
        writer.write(frame)
    writer.release()
    print('end',g.p.state,g.log,n.stats())
    assert g.p.state=='DONE'
finally:ctl.close();s.close();n.close()
