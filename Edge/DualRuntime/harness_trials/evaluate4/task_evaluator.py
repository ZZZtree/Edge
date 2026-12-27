"""RGB-only outcome monitor. No simulator imports, no network in the control loop."""
import cv2,numpy as np,time,json,hashlib,sqlite3,os
from collections import deque
from pathlib import Path
from dualloop.color_perception import mask

def features(ims,ref,gx):
    if len(ims)!=3 or any(im is None or im.shape!=(600,960,3) or im.dtype!=np.uint8 or im[::8,::8].std()<2 for im in ims):return None
    top,left,right=[mask(im,ref.hue) for im in ims]
    sign=np.sign(ref.y)
    def crop(x,y):
        z=x-25.43
        u=int(480-y*545*436.5/((z+503)*.70710678))
        v=int(300+(503-z)*436.5/(503+z))
        return top[v-26:v+26,max(0,u-50):u+50]
    goal=crop(gx,sign)
    u=int(480-ref.y*436.5/((ref.x-25+503)*.70710678));v=int(ref.row)
    src=top[v-20:v+20,max(0,u-39):u+39]
    return [float(x)/3000 for x in (goal.sum(),src.sum(),left[270:385,410:555].sum(),right[270:385,410:555].sum())]

class Outbox:
    def __init__(self,path):
        self.path=Path(path);self.path.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.execute('create table if not exists episode(id text primary key, body text, status text, reply text)')
    def db(self):return sqlite3.connect(self.path/'review.sqlite',timeout=3)
    def put(self,data,frames):
        key=hashlib.sha256(json.dumps([data[k] for k in ('task','revision','node','attempt','reason')]).encode()).hexdigest()[:24]
        with self.db() as db:
            if db.execute("select 1 from episode where id=?",(key,)).fetchone():return key
        files=[]
        for stage,stamp,im in frames:
            name=f'{key}-{stage}-{stamp}.jpg'
            if not cv2.imwrite(str(self.path/name),im,[cv2.IMWRITE_JPEG_QUALITY,82]):raise IOError('evidence')
            files.append(name)
        with self.db() as db:
            db.execute('insert or ignore into episode values(?,?,?,NULL)',(key,json.dumps(dict(data,evidence=files),ensure_ascii=False),'pending'))
        return key

if __package__:
    from .contracts import compile_effects,STEPS,summarize,compare
else:
    from contracts import compile_effects,STEPS,summarize,compare

class Monitor:
    def bind(self,graph,obs):
        self.contracts=compile_effects(graph,obs)
        return self.contracts

    def __init__(self,root,task,goal,weights=None,audit_rate=.05,novel=False):
        self.out=Outbox(root);self.task=task;self.goal=goal
        self.weights=json.loads(Path(weights).read_text()) if weights else None
        self.frames={};self.history={};self.log=[];self.attempt={};self.rate=audit_rate;self.novel=novel
    def observe(self,node,stage,views,ref,gx,revision,dependencies,tick):
        start=time.monotonic_ns()
        if stage=='approach' or node not in self.history:
            self.history[node]=[];self.frames[node]=deque(maxlen=6)
            self.attempt[node]=self.attempt.get(node,0)+1
        h=self.history[node];frames=self.frames[node]
        feat=features(views,ref,gx)
        if feat is not None:
            frames.append((stage,start,np.hstack([cv2.cvtColor(cv2.resize(im,(256,160)),cv2.COLOR_RGB2BGR) for im in views])))
        status='RUNNING';reason='in_progress';p=None
        if feat is None:status,reason='UNKNOWN','camera_loss'
        elif h and tick<=h[-1][0]:status,reason='UNKNOWN','stale'
        elif stage in ('done','verify'):
            lift=next((f for _,s,f in h if s=='lift'),None)
            carry=next((f for _,s,f in h if s=='carry'),None)
            if lift and carry and self.weights and node=='p00' and ref.hue=='blue' and abs(gx-435)<1:
                w=self.weights
                a=np.tanh(np.array(lift+carry+feat)@w['a']+w['b'])
                logits=a@w['c']+w['d'];pr=np.exp(logits-logits.max());pr/=pr.sum()
                p=dict(zip(w['classes'],pr.tolist()))
            if feat[0]<.17:
                if feat[1]<.13:status,reason='UNKNOWN','target_unseen'
                else:status,reason='FAILED',('suspected_drop' if lift and lift[1]<.45 else 'miss_or_return')
            elif feat[1]>.55:status,reason='UNKNOWN','conflicting_regions'
            elif stage=='done':status,reason='RUNNING','check_stability'
            elif not h or h[-1][2] is None or h[-1][2][0]<.17 or abs(h[-1][2][0]-feat[0])>.12:
                status,reason='UNKNOWN','unstable'
            elif p and p.get('placed',0)<.60:status,reason='UNKNOWN','model_conflict'
            else:status,reason='SUCCESS','stable_goal'
        elif len(h)>=2 and h[-2][1]==h[-1][1]==stage and all(f and np.max(np.abs(np.subtract(f,feat)))<.02 for _,_,f in h[-2:]):
            status,reason='UNKNOWN','stalled'
        h.append((tick,stage,feat))
        event=dict(task=self.task,goal=self.goal,node=node,stage=stage,revision=revision,dependencies=list(dependencies),tick=int(tick),attempt=self.attempt[node],expected=STEPS[stage],observed=compare(stage,feat,2 if ref.y>0 else 3,status),status=status,reason=reason,features=feat,model=p)
        event['difference']=summarize(h,2 if ref.y>0 else 3)
        event['difference']['steps'][-1]['observed']=event['observed']
        if reason in ('stale','stalled','model_conflict','unstable'):event['difference']['first_deviation']=event['difference']['first_deviation'] or stage
        audit=status=='SUCCESS' and (self.novel or int(hashlib.sha256((self.task+node).encode()).hexdigest()[:8],16)/2**32<self.rate)
        if status in ('UNKNOWN','FAILED') or audit:
            event['route']='audit' if audit else 'reobserve' if status=='UNKNOWN' else 'local_repair'
            event['history']=[(s,x) for _,s,x in h[-6:]]
            event['ticket']=self.out.put(event,frames)
        event['ms']=round((time.monotonic_ns()-start)/1e6,3);self.log.append(event)
        return event
    def escalate(self,batch,revision,reason):
        for node in batch:
            history=[z for z in self.log if z['node']==node]
            if history and history[-1]['status']=='SUCCESS':continue
            data=dict(task=self.task,goal=self.goal,node=node,revision=revision,stage=history[-1]['stage'] if history else 'precheck',status='UNKNOWN',reason=reason,attempt=self.attempt.get(node,0),route='teacher_review',history=[(e['stage'],e['status'],e['reason']) for e in history[-10:]])
            data['contract']=getattr(self,'contracts',{}).get(node)
            data['difference']=history[-1].get('difference') if history else None
            data['ticket']=self.out.put(data,self.frames.get(node,[]))
            self.log.append(data)
