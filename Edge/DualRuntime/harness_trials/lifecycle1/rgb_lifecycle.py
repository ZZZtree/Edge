"""Single motion owner. Dependency gates on RGB observations, time in 1 ms player ticks."""
import cv2,numpy as np
from .color_perception import mask
from graphlib import TopologicalSorter

class Life:
    def __init__(self,graph,obs,reads,stations,record):
        self.log=record['object_events']=[]
        self.obs=obs; self.stations=stations
        self.read={k:{k,*reads.get(k,())} for k in graph}
        if set(reads)-set(graph):raise ValueError('unknown consumer')
        for k,refs in self.read.items():
            if refs-set(graph):raise ValueError('unknown object')
            graph[k]=sorted(set(graph[k])|(refs-{k}))
        tuple(TopologicalSorter(graph).static_order())
        self.done=set()
        self.heat={}
        self.grace=500
        self.state={k:dict(phase='UNKNOWN',rev=0,last=-1,anchor=None,start=None,n=0) for k in graph}
        self.log.append(dict(event='dependencies',reads={k:sorted(v) for k,v in self.read.items()}))
    def set(self,k,phase,t):
        s=self.state[k]
        if s['phase']!=phase:
            s['phase']=phase;s['rev']+=1
            self.log.append(dict(event=phase,key=k,tick=t,rev=s['rev']))
    def observe(self,k,t,p):
        s=self.state[k]
        if t<=s['last']:return
        gap=t-s['last'];s['last']=t
        if p is None:
            s.update(anchor=None,n=0,start=None);self.set(k,'UNKNOWN',t);return
        a=s['anchor']
        moved=a is not None and (np.linalg.norm(np.subtract(p[:2],a[:2]))>2 or abs(p[2]-a[2])>.12*a[2] or abs(p[3]-a[3])>3 or abs(p[4]-a[4])>3)
        if moved or a is None or gap>250:
            s.update(anchor=p,start=t,n=1)
            if moved:s['rev']+=1
            self.set(k,'MOVING' if moved else 'SETTLING',t)
        else:
            s['n']+=1
            self.set(k,'STABLE' if s['n']>=3 and t-s['start']>=200 else 'SETTLING',t)
    def sample(self,keys,t,image):
        groups={}
        for k in sorted(keys):
            o=self.obs[k]
            if o.hue not in groups:
                _,_,stats,cent=cv2.connectedComponentsWithStats(mask(image,o.hue))
                groups[o.hue]=[(u,v,float(area),float(w),float(h)) for (_,_,w,h,area),(u,v) in zip(stats[1:],cent[1:]) if area>600]
            x,y=o.x,o.y
            if k in self.done:
                if k.startswith('p'):x,y=self.stations[int(k[1])],np.sign(y)*545
                else:x,y=(435,575)[int(k[1])],-np.sign(y)*100
            dx=x-25.43;depth=(dx+503)*.70710678
            u=480-y*436.5/depth;v=300+(503-dx)*.70710678*436.5/depth
            matches=[p for p in groups[o.hue] if np.hypot(p[0]-u,p[1]-v)<(36 if k.startswith('p') else 45)]
            self.observe(k,t,matches[0] if len(matches)==1 else None)
    def commit(self,batch,t):
        self.done.update(batch)
        for k in batch:
            self.set(k,'RELEASED',t)
            self.state[k].update(anchor=None,n=0,start=None)
        live=set().union(*(refs for k,refs in self.read.items() if k not in self.done))
        for k in self.done-live:self.set(k,'INACTIVE',t)
    def gate(self,c,dag,player,snap,views):
        deps=set().union(*(self.read[k] for k in c.batch))
        start=player.n
        for obj in sorted(self.state):
            consumers=[k for k,refs in self.read.items() if obj in refs and k not in self.done]
            level='HOT' if obj in deps else ('WARM' if any(set(dag.graph[k])<=self.done|set(c.batch) for k in consumers) else 'COLD' if consumers else 'INACTIVE')
            if level!=self.heat.get(obj):
                self.heat[obj]=level
                self.log.append(dict(event='tier',key=obj,level=level,tick=start,remaining=len(consumers)))

        while True:
            c.check();self.sample(deps,player.n,views[0])
            blocked=[k for k in c.batch if any(self.state[r]['phase']!='STABLE' for r in self.read[k])]
            elapsed=player.n-start
            if not blocked:
                self.ticket={k:self.state[k]['rev'] for k in deps}
                self.log.append(dict(event='ready',batch=list(c.batch),ticks=elapsed,versions={k:self.state[k]['rev'] for k in sorted(deps)}))
                return views
            if elapsed>=self.grace and dag.enabled:
                other=[k for k,d in dag.graph.items() if k not in dag.done|dag.pending|set(blocked) and set(d)<=dag.done]
                if other and all(k.startswith('p') and k not in dag.retried for k in blocked):
                    for k in blocked:dag.defer(k,'object unstable')
                    self.log.append(dict(event='yield',blocked=blocked,other=other,tick=player.n))
                    return None
            if elapsed>=2000:
                self.log.append(dict(event='timeout',blocked=blocked,tick=player.n))
                raise ValueError('unstable or missing '+','.join(blocked))
            player.wait(100)
            views=snap(c.batch[0]+'_stable_'+str(elapsed+100))

    def validate(self,batch,t):
        for k in set().union(*(self.read[n] for n in batch)):
            s=self.state[k]
            if self.ticket.get(k)!=s['rev'] or s['phase']!='STABLE' or t-s['last']>250:
                raise ValueError('expired observation '+k)

def parse_dependencies(text):
    """Optional explicit stability clauses following the ordinary sorting prompt."""
    import re
    if '依赖：' not in text:return text,{}
    main,clauses=text.split('依赖：',1)
    names={'蓝色短柱甲':'p00','蓝色短柱乙':'p10','绿色短柱甲':'p01','绿色短柱乙':'p11','右侧橙色长杆':'t0','左侧橙色长杆':'t1'}
    reads={}
    for clause in re.split('[；;]',clauses.strip().rstrip('。')):
        m=re.fullmatch(r'(.+?)稳定后再整理(.+)',clause.strip())
        if not m or any(x not in names for x in m.groups()):raise ValueError('无法识别物体依赖 '+clause)
        a,b=map(names.get,m.groups())
        if a==b:raise ValueError('物体不能依赖自身')
        reads.setdefault(b,[]).append(a)
    return main,reads
