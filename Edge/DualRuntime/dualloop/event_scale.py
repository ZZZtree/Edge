"""Synthetic delta replay, excluding sensing and change extraction."""
from .object_events import ObjectEvents
from statistics import median
from time import perf_counter_ns
import json

def replay(n, polling):
    t = ObjectEvents({"1":dict(target=1,goal="盘"),"2":dict(target=2,goal="盒")},True)
    t.feedback(1,True)
    t.subscribe(2)
    versions = [0]*n
    prev = versions.copy()
    count = 0
    start = perf_counter_ns()
    for tick in range(3000):
        # Exactly one supplied change per tick; every 100th affects the target.
        i = 2 if tick%100 == 0 else 3+tick%(n-2)
        versions[i-1] += 1
        for j in (range(1,n+1) if polling else (i,)):
            if prev[j-1] == versions[j-1]:
                continue
            prev[j-1] = versions[j-1]
            if t.changed(j):
                count += 1
                t.subscribe(2)
    elapsed=(perf_counter_ns()-start)/1e6
    assert versions==prev and count==30
    return elapsed

if __name__=="__main__":
    for n in [3,30,100]:
        samples={True:[],False:[]}
        for j in range(11):
            for polling in (bool(j%2),not bool(j%2)):
                samples[polling].append(replay(n,polling))
        print(json.dumps(dict(objects=n, polls_ms=median(samples[True]),
                              events_ms=median(samples[False]),trials=samples)))
