import ctypes as C,subprocess as sp,threading,queue,audioop,time
class Synth:
    def __init__(self):
        self.lib=l=C.CDLL('libespeak-ng.so.1')
        self.rate=l.espeak_Initialize(2,40,None,0)
        if self.rate<1 or l.espeak_SetVoiceByName(b'cmn'):raise RuntimeError('cmn synthesis unavailable')
        l.espeak_SetParameter(1,165,0)
        self.callback=C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_int,C.c_void_p)(self._chunk)
        l.espeak_SetSynthCallback(self.callback)
    def _chunk(self,p,n,ev):
        if p and n:
            try:self.write(C.string_at(p,n*2))
            except Exception:return 1
        return int(self.stop())
    def stream(self,text,write,stop=lambda:False):
        self.write=write;self.stop=stop
        b=text.encode()
        return self.lib.espeak_Synth(b,C.c_size_t(len(b)+1),0,1,0,1,None,None)
    def pcm(self,text):
        a=[];self.stream(text,a.append)
        return audioop.ratecv(b''.join(a),2,1,self.rate,16000,None)[0]+bytes(32000)
class Voice:
    def __init__(self,n,send,notify):
        self.n=n;self.send=send;self.notify=notify
        self.enabled=threading.Event();self.quit=threading.Event()
        self.epoch=0;self.jobs=queue.Queue();self.inp=None;self.out=None
        self.threads=[threading.Thread(target=f,daemon=True) for f in (self.listen,self.speak)]
        for t in self.threads:t.start()
    def cut(self):
        self.epoch+=1
        p=self.out
        if p and p.poll() is None:p.terminate()
    def toggle(self,on):
        if on:self.enabled.set()
        else:
            self.enabled.clear();self.cut()
            p=self.inp
            if p and p.poll() is None:p.terminate()
    def say(self,text):
        if self.enabled.is_set():
            self.cut();self.jobs.put((self.epoch,text))
    def speak(self):
        try:synth=Synth()
        except Exception as exc:
            self.notify(str(exc));return
        while not self.quit.is_set():
            try:k,text=self.jobs.get(timeout=.2)
            except queue.Empty:continue
            if k!=self.epoch:continue
            with sp.Popen(['paplay','--raw','--format=s16le','--channels=1','--rate='+str(synth.rate),'--latency-msec=60'],stdin=sp.PIPE,bufsize=0) as p:
                self.out=p
                synth.stream(text,p.stdin.write,lambda:k!=self.epoch)
                p.stdin.close()
                if p.wait() and k==self.epoch:self.notify('音频输出不可用')
                self.out=None
    def feed(self,b):
        self.loud=getattr(self,'loud',0)+1 if audioop.rms(b,2)>700 else 0
        if self.loud==3:self.cut()
        text=self.n.audio(b)
        if not text or not self.enabled.is_set():return
        self.notify('听到 '+text)
        if '[unk]' in text:return
        if text.startswith('小助手') and text[3:] in {'跟随','开始跟随','慢一点','快一点','暂停','停止','继续','靠近一点','远一点','你在做什么','状态','协作演示'}:self.send(text[3:])
        elif text in ('暂停','停止','停下'):self.send('停止' if text=='停下' else text)
    def listen(self):
        while not self.quit.is_set():
            if not self.enabled.wait(.2):continue
            try:
                with sp.Popen(['parec','--raw','--format=s16le','--channels=1','--rate=16000','--latency-msec=60'],stdout=sp.PIPE) as p:
                    self.inp=p;self.loud=0
                    while self.enabled.is_set():
                        b=p.stdout.read(1280)
                        if not b:break
                        self.feed(b)
                    if p.poll() is None:p.terminate()
                    self.inp=None
                self.n.audio(b'')
                if self.enabled.is_set():raise RuntimeError('请检查默认录音设备')
            except Exception as e:
                self.notify(str(e));self.toggle(False)
    def close(self):
        self.quit.set();self.toggle(False)
        for t in self.threads:t.join()
if __name__=='__main__':
    from eh import Native
    n=Native()
    try:
        t=Synth()
        for word in ['小助手开始跟随','小助手慢一点','小助手快一点','暂停','停止','小助手继续','小助手靠近一点','小助手你在做什么']:
            pcm=t.pcm(word)
            print(word,'=>',''.join(n.audio(pcm[k:k+1280]) for k in range(0,len(pcm),1280))+n.audio(b''))
        print(n.stats())
    finally:n.close()
