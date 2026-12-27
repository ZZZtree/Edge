from cup_sim import np,cv2,observe,plane,target,fit
from follow_policy import Follow
class Patch:
    def __init__(self):
        self.tpl=None
    def read(self,im,click=None):
        if click is not None:
            u,v=click
            if 550<u<900 and 200<v<420:
                tpl=im[v-24:v+24,u-32:u+32].copy()
                if tpl.std(axis=(0,1)).max()<25:return None
                self.tpl=tpl
        if self.tpl is None:return observe(im)
        score=cv2.matchTemplate(im[200:430,540:930],self.tpl,cv2.TM_CCOEFF_NORMED)
        _,a,_,(x,y)=cv2.minMaxLoc(score)
        score[max(0,y-25):y+26,max(0,x-32):x+33]=-1
        if a<.66 or a-score.max()<.08:return None
        return plane(572+x,224+y)

class Session:
    # Edges depend on readiness or completion. Follow remains active until release.
    graph={'lift':{'ready'},'hold':{'lift'},'return':{'hold'},'finish':{'return'}}
    def __init__(self,s):
        self.p=Follow();self.s=s;self.tracker=Patch()
        self.log=[];self.cancel()
        self.rest=s.w.home[0,:7].copy()
        err,self.high=fit(s.w,target(s.w,1570,435,430,55),self.rest)
        if err>1:raise ValueError(('left',err))
    def cancel(self):
        self.left=None;self.active=False;self.done=set();self.i=0
    def route(self,cmd):
        if cmd=='协作演示':
            self.cancel()
            self.p.command('跟随')
            self.active=True
            self.log=[]
            self.start=self.s.w.cmd[0,:7].copy()
            return '右手持续跟随，左手抬起后回位'
        v=self.p.version
        r=self.p.command(cmd)
        if self.p.version!=v and self.p.state in ('SEARCH','STOPPED','WAIT') and cmd not in ('继续','恢复','继续跟随'):self.cancel()
        return r
    def step(self,xy):
        p=self.p
        goal=p.tick(xy)
        left=None;finish=False
        if self.active and goal is not None:
            self.done.add('ready')
            name=next(k for k,d in self.graph.items() if k not in self.done and d<=self.done)
            self.left=name
            self.i+=1
            count={'lift':25,'hold':15,'return':25,'finish':1}[name]
            f=self.i/count;f=f*f*(3-2*f)
            if name=='lift':left=self.start+f*(self.high-self.start)
            if name=='return':left=self.high+f*(self.rest-self.high)
            if self.i==count:
                self.done.add(name);self.log.append(name);self.i=0
                finish=name=='finish'
        if not self.s.move(goal,p.speed,left):
            self.cancel();p.state='BLOCKED';p.version+=1
        elif finish:
            self.cancel();p.state='DONE';p.version+=1

