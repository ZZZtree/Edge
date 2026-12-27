from concurrent.futures import ThreadPoolExecutor
from mix import Session
import queue,time,threading,re
class Control:
    def __init__(self,n,g,notify,say):
        self.n=n;self.g=g;self.notify=notify;self.say=say
        self.lock=threading.Lock();self.seq=0
        self.fast=queue.SimpleQueue()
        self.pending=None;self.work=None;self.pool=ThreadPoolExecutor(1)
    def submit(self,t):
        t=t.strip().strip('。！？?')
        if not t:return
        with self.lock:
            self.seq+=1
            self.n.cancel()
            self.pending=None
            if t in ('停止','暂停','停止运动','急停','不用了','先停一下','取消','停下','停止跟随'):
                self.fast.put((self.seq,'停止' if t=='停下' else t))
            else:self.pending=(self.seq,t)
    def apply(self,t):
        r=self.g.route(t)
        self.notify(t+'  →  '+r)
        if '未识别' in r:self.say('无法确认，请重新说明')
        elif t=='状态':self.say('当前状态为'+{'PAUSED':'已暂停','RUNNING':'追踪中','LOST':'目标丢失','SEARCH':'搜索中','WAIT':'等待中','BLOCKED':'受阻'}.get(self.g.p.state,'未执行'))
        else:self.say('已收到')
    def poll(self):
        with self.lock:
            while not self.fast.empty():self.apply(self.fast.get()[1])
            if self.work and self.work.done():
                try:
                    reply=self.work.result()
                    if self.token==(self.seq,self.g.p.version,self.g.p.state) and time.monotonic()-self.sent<6:
                        self.apply(reply)
                    else:self.notify('意图已过期，请按当前状态重新输入')
                except Exception as e:self.notify(str(e))
                self.work=None
            if not self.pending:return
            seq,t=self.pending
            if t in ('跟随','慢一点','快一点','靠近一点','远一点','状态','继续','协作演示','杯子移动后再跟随','开始跟随','你在做什么') or re.fullmatch(r'跟随\s*[1-9][0-9]?\s*秒',t):
                self.pending=None
                self.apply('跟随' if t=='开始跟随' else t)
            elif not self.work:
                self.pending=None
                self.token=seq,self.g.p.version,self.g.p.state
                self.sent=time.monotonic()
                self.work=self.pool.submit(self.n.ask,t,self.g.p.state)
    def close(self):
        self.n.cancel();self.pool.shutdown(wait=True)

