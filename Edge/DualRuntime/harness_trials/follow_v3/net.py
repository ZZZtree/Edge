import time,threading
from concurrent.futures import ThreadPoolExecutor
from eh import Native,C
class Runtime(Native):
    def configure(self,chunk,order,yielding,lean=0):
        if chunk not in [8,16,32,64,512] or order not in ['fifo','priority','edf']:raise ValueError()
        self.L.select44(1+2*int(lean)+(chunk<<8))
        self.L.duplex_config(['fifo','priority','edf'].index(order),int(yielding))
    def world(self,fn):
        out=[]
        def run():
            try:out.append(fn());return 0
            except Exception as e:print('detector',e);return -1
        if self.L.submit_world(0,self.cb(run)) or not out:raise RuntimeError('world inference failed')
        return out[0]
class Vision:
    def __init__(self,n):
        self.n=n;self.worker=ThreadPoolExecutor(1)
        self.model=self.worker.submit(self.load).result()
        self.job=None;self.next=0;self.result=[];self.age=0
    def load(self):
        from detector import World
        return World()
    def detect(self,im):
        return self.n.world(lambda:self.worker.submit(self.model,[im]).result()[0])
    def update(self,im,gen,interval=.16):
        now=time.monotonic()
        if self.job and self.job.done():
            data=self.job.result()
            if gen==self.tag:self.result=data;self.age=self.ts;self.result_gen=gen
            self.job=None
        if self.job is None and now>=self.next:
            self.tag=gen;self.ts=now;self.next=now+interval
            self.job=self.pool.submit(self.detect,im)
        return self.result if now-self.age<.4 and getattr(self,"result_gen",None)==gen else []
    def start(self):
        self.pool=ThreadPoolExecutor(1)
    def close(self):
        if hasattr(self,'pool'):self.pool.shutdown()
        self.worker.shutdown()

