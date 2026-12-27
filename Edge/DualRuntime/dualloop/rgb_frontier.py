"""Recompute the runnable frontier after a failed, released short-object action."""
class Frontier:
    def __init__(self,graph,enabled,record):
        self.graph=graph
        self.enabled=record['dynamic_dag']=enabled
        self.events=record['reschedule']=[]
        self.done=set()
        self.pending=set()
        self.retried=set()
        self.version=0

    def blocked(self):
        nodes=set(self.pending)
        while True:
            more={k for k,deps in self.graph.items() if nodes.intersection(deps)}
            if more<=nodes:return nodes-self.pending
            nodes.update(more)

    def defer(self,key,reason):
        if not self.enabled or key in self.retried or key in self.pending or not key.startswith('p'):
            raise ValueError(reason)
        self.pending.add(key)
        self.version+=1
        self.events.append(dict(event='suspend',key=key,reason=reason,blocked=sorted(self.blocked()),version=self.version))

    def next(self):
        available=sorted(k for k,deps in self.graph.items() if k not in self.done and set(deps)<=self.done)
        independent=tuple(k for k in available if k not in self.pending)
        if independent and not (getattr(self,'immediate',False) and self.pending):
            if hasattr(self,'resources'):
                chosen=[];taken=set()
                for k in independent:
                    if taken.isdisjoint(self.resources[k]):
                        chosen.append(k);taken.update(self.resources[k])
                return tuple(chosen)
            return independent
        for key in available:
            if key in self.pending and key not in self.retried:
                self.pending.remove(key)
                self.retried.add(key)
                self.events.append(dict(event='resume',key=key,version=self.version))
                return (key,)
        raise ValueError('unresolved dependencies')

    def complete(self,batch):
        self.done.update(set(batch)-self.pending)
        self.events.append(dict(event='commit',batch=list(batch),done=sorted(self.done),version=self.version))
