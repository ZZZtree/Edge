"""One simulation writer, commands cross the thread boundary as immutable strings."""
import numpy as np
import re

class Follow:
    def __init__(self):
        self.state='IDLE'
        self.speed=1.
        self.gap=95
        self.version=0
        self.hits=0
        self.last=None
        self.anchor=None
        self.wait_motion=False
        self.remaining=None
        self.reply='等待跟随指令'
    def command(self,text):
        t=text.strip().strip('。！？?')
        if t in ('状态','你在做什么','你在干什么','你现在在做什么'):
            return f'{self.state}，右手跟随，侧向距离 {self.gap} mm，速度 {self.speed:.2f}'
        duration=re.fullmatch(r'跟随\s*([1-9][0-9]?)\s*秒',t)
        if duration or t=='杯子移动后再跟随':
            self.wait_motion=not duration
            self.remaining=int(duration[1])*25 if duration else None
            self.state='WAIT' if self.wait_motion else 'SEARCH'
        elif t in ('停止','取消','不用了','停止运动','停止跟随','急停'):
            self.state='STOPPED'
        elif t in ('暂停','等一下','先停一下','停一下'):
            if self.state in ('IDLE','STOPPED','DONE'):return '当前没有任务'
            self.state='PAUSED'
        elif re.fullmatch('(请)?(让)?(你的)?(机械臂|右手|机械手)?跟(随|着|踪)(我的|这个|那个)?(杯子|杯)(移动|动)?',t) or t=='跟随':
            self.wait_motion=False
            self.remaining=None
            self.state='SEARCH'
        elif self.state in ('STOPPED','IDLE','DONE'):return '请先开始跟随杯子'
        elif t in ('继续','恢复','继续跟随'):
            if self.state not in ('PAUSED','LOST','BLOCKED'):return '无需恢复'
            self.state='SEARCH'
        elif t in ('慢一点','快一点','再慢一点','再快一点'):
            self.speed=max(.25,min(1.5,self.speed+(-.25 if '慢' in t else .25)))
        elif t in ('靠近一点','远一点','再靠近一点','再远一点'):
            self.gap=max(75,min(125,self.gap+(-10 if '近' in t else 10)))
        else:return '未识别，保持原状态'
        self.anchor=None
        self.version+=1
        self.last=None
        self.hits=0
        return self.command('状态')
    def tick(self,xy):
        if self.state in ('IDLE','PAUSED','STOPPED','BLOCKED','DONE'):return None
        if self.remaining==0:
            self.state='DONE'
            return None
        if xy is None or not np.isfinite(xy).all():
            self.anchor=None
            self.state='LOST'
            self.hits=0
            self.last=None
            return None
        if self.wait_motion:
            self.state='WAIT'
            if self.anchor is None:self.anchor=xy.copy()
            if np.linalg.norm(xy-self.anchor)<12:return None
            self.wait_motion=False
            self.state='SEARCH'
        if self.last is not None and np.linalg.norm(xy-self.last)>35:
            self.hits=0
            self.state='SEARCH'
        self.last=xy.copy()
        self.hits+=1
        if self.hits<3:return None
        x,y=xy
        if not (375<x<540 and -500<y-self.gap<-265):
            self.state='BLOCKED'
            return None
        if self.remaining is not None:self.remaining-=1
        self.state='RUNNING'
        return np.array([x,y-self.gap,-25.])

