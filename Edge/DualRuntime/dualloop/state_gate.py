"""Versioned state and downstream-space checks for the simulation lane."""
from .object_events import ObjectEvents
from dataclasses import dataclass
from time import monotonic_ns
@dataclass(frozen=True)
class Evidence:
    version:int
    stamp:int
    valid:bool
    satisfied:bool
    delta:float=0.
class Manager(ObjectEvents):
    def __init__(self):
        super().__init__({},True)
        self.facts={};self.rev={}
    def update(self,key,valid,satisfied,delta=0.,age=0):
        version=self.rev.get(key,0)+1
        self.rev[key]=version
        self.facts[key]=Evidence(version,monotonic_ns()-int(age*1e9),valid,satisfied,delta)
        self.changed(key);self.log('update',key=key,version=version)
    def ticket(self,keys):
        self.subscriptions.update(keys)
        return {k:self.rev.get(k,0) for k in keys}
    def gate(self,ticket):
        now=monotonic_ns();decision='A'
        for key,ver in ticket.items():
            f=self.facts.get(key)
            if not f or not f.valid or now-f.stamp>2_000_000_000:return 'C'
            if not f.satisfied:return 'D'
            if f.version!=ver or abs(f.delta)>5:decision='B'
        return decision
    def order(self,mode,obs,nodes,answer=''):
        if mode=='A0':return [0,-1,1]
        if mode=='A2':
            if len(answer)!=2 or answer[1] not in 'PMC':return []
            k={'P':1,'M':-1,'C':0}[answer[1]]
            return list(dict.fromkeys([k,0,-1,1]))
        x,y=nodes[0]['dst'];u,v=nodes[1]['dst']
        if 0 not in nodes[1]['parents']:return [0,-1,1]
        close=abs(v-y)<sum(o['length'] for o in obs)/2+20
        rel=('L' if u<x else 'R') if close else 'F'
        if mode=='A3':
            if answer[:1]!=rel:self.log('conflict',model=answer,observed=rel)
            else:rel=answer[0]
        margin=sum(o['diameter'] for o in obs)/2+22
        if rel=='F' or abs(u-x)>=margin:return [0,-1,1]
        k=1 if rel=='L' else -1
        return [k,0,-k]
