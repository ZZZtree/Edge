"""One non-preemptive GPU slot; calibrated with the earlier isolated Orin runs.
Vosk is CPU-only, so it is intentionally absent here. Not a CUDA timing model.
"""
import argparse, csv, json, math
from statistics import median
from pathlib import Path
from collections import defaultdict
from dataclasses import dataclass

@dataclass
class Job:
    kind: str
    release: float
    deadline: float
    costs: list
    seq: int
    ready: float
    step: int = 0

def calibrated(path):
    with open(path, newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['mode']=='solo']
    cost = lambda r: float(r['end_ms'])-float(r['start_ms'])
    table = {t:median(cost(r) for r in rows if r['task']==t) for t in ('vision','policy')}
    llm = [r for r in rows if r['task']=='llm']
    first = lambda r: float(r['first_ms'])
    table['decode'] = median((cost(r)-first(r))/15 for r in llm)
    for chunks in (1,8):
        table[chunks] = median(first(r) for r in llm[int(chunks==8)::2])/chunks
    return table

def simulate(cost, order, chunks, duration=12000, gap=3000, burst=1, capacity=64):
    arrivals, ready, trace = [], [], []
    priority = {'policy':0, 'vision':1, 'llm':2}
    for name, period, offset in [('policy',20,0),('vision',33,0),('llm',gap,100)]:
        for t in range(offset,duration,period):
            llm = name=='llm'
            steps = [cost[chunks]]*chunks+[cost['decode']]*15 if llm else [cost[name]]
            for _ in range(burst if llm else 1):
                arrivals.append(Job(name,t,math.inf if llm else t+period,steps,len(arrivals),t))
    arrivals.sort(key=lambda j:(j.release,j.seq))
    def rank(j):
        rank0 = {'fifo':0, 'priority':priority[j.kind], 'edf':j.deadline}[order]
        return (rank0,j.ready,j.seq)
    i, t, refused, peak = 0,0,0,0
    times = defaultdict(list)
    misses = 0
    while i<len(arrivals) or ready:
        if not ready:
            t = max(t,arrivals[i].release)
        while i<len(arrivals) and arrivals[i].release<=t:
            if len(ready)<capacity:
                ready.append(arrivals[i])
            else:
                refused+=1
            i+=1
        peak = max(len(ready),peak)
        job = min(ready,key=rank)
        dt = job.costs[job.step]
        trace.append(dict(name=job.kind,pid=1,tid=1,ph='X',ts=round(t*1000),
                          dur=round(dt*1000),args=dict(request=job.seq,step=job.step)))
        t += dt
        job.ready = t
        job.step += 1
        if job.step == len(job.costs):
            times[job.kind].append(t-job.release)
            misses += t>job.deadline
            ready.remove(job)
    completed = sum(map(len,times.values()))
    if completed+refused!=len(arrivals) or peak>capacity:
        raise ValueError("accounting")
    row = dict(order=order,chunk=512//chunks,arrivals=len(arrivals),completed=completed,
               rejected=refused,peak=peak,missed=misses,drain_ms=round(max(0,t-duration),2))
    for name in priority:
        x = sorted(times[name])
        row[name+'_p99'] = round(x[math.ceil(.99*len(x))-1],3) if x else None
    return row, trace

if __name__=='__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--duration',type=int,default=12000)
    a.add_argument('--gap',type=int,default=3000)
    a.add_argument('--burst',type=int,default=1)
    a.add_argument('--capacity',type=int,default=64)
    a.add_argument('--out',default='simulation')
    args = vars(a.parse_args())
    folder = Path(args.pop('out'))
    if min(args.values())<=0:
        a.error('positive values required')
    folder.mkdir(exist_ok=True)
    cost = calibrated(Path(__file__).with_name('calibration.csv'))
    rows = []
    for policy in ['fifo','priority','edf']:
        for pieces in [1,8]:
            r, trace = simulate(cost,policy,pieces,**args)
            if (r,trace)!=simulate(cost,policy,pieces,**args):
                raise ValueError("nondeterminism")
            rows.append(r)
            (folder/f"{policy}-{512//pieces}.json").write_text(json.dumps(dict(traceEvents=trace)))
    with (folder/'simulation.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print((folder/'simulation.csv').read_text())
