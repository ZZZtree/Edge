"""Conservative single-slot GPU simulation calibrated from the Orin solo trace.
A cooperative turn rechecks periodic releases after each LLM step.
This is a blocking illustration, not a CUDA concurrency predictor.
"""
import csv
from pathlib import Path
from statistics import median
from math import ceil
import sys

def run(path):
    with open(path, newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['mode']=='solo']
    def cost(r):
        return float(r['end_ms'])-float(r['start_ms'])
    service = {key:median(cost(r) for r in rows if r['task']==key)
               for key in ['policy','vision']}
    llm = [r for r in rows if r['task']=='llm']
    def first(r):
        return float(r['first_ms'])
    token = median((cost(r)-first(r))/15 for r in llm)
    for pieces in (1,8):
        prefill = median(first(r) for r in llm[0 if pieces==1 else 1::2])/pieces
        events = []
        for key,period in [('policy',20),('vision',33)]:
            for release in range(0,12000,period):
                events.append((release,key,service[key]))
        for release in range(100,12000,3000):
            events.append((release,'llm',[prefill]*pieces+[token]*15))
        events.sort()
        pending,background=[],[]
        t=0; lat={'policy':[],'vision':[]}
        while events or pending or background:
            if not (pending or background):
                t=max(t,events[0][0])
            while events and events[0][0]<=t:
                release,key,work=events.pop(0)
                if key=='llm':
                    background.extend(work)
                else:
                    pending.append((release,key,work))
            if pending:
                release,key,work=pending.pop(0)
                t+=work
                lat[key].append(t-release)
            else:
                t+=background.pop(0)
        for k,deadline in [('policy',20),('vision',33)]:
            x=sorted(lat[k])
            print(f'{512//pieces},{k},{len(x)},{sum(v>deadline for v in x)},{x[ceil(.99*len(x))-1]:.3f}')
if __name__=='__main__':
    print('prefill_chunk,task,count,miss,p99_ms')
    run(Path(sys.argv[1] if len(sys.argv)>1 else 'calibration.csv'))
