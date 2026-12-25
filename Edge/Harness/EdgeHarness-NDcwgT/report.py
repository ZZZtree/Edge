"""Aggregate edge_bench traces. Python standard library only."""
from collections import defaultdict
import csv
import math
import statistics as st
import sys
from pathlib import Path
import json

def read(path):
    with open(path,encoding="utf8",newline="") as f:
        rows=list(csv.DictReader(f))
    for r in rows:
        for key in ['release_ms','start_ms','end_ms','first_ms','checksum']:
            r[key]=float(r[key])
            assert math.isfinite(r[key])
        assert r['end_ms']>=r['start_ms']>=r['release_ms']-.001
        r['lat']=r['end_ms']-r['release_ms']
    return rows

def metrics(rows):
    key=rows[0]['task']
    deadline={'vision':33,'policy':20}.get(key)
    x=sorted(r['lat'] for r in rows)
    misses=sum(v>deadline for v in x) if deadline else ''
    fields=dict(n=len(rows),p50_ms=st.median(x),p99_ms=x[math.ceil(.99*len(x))-1],
                max_ms=x[-1],misses=misses,miss_pct=misses*100/len(x) if deadline else '',
                ttft_mean_ms='',decode_tps='',mean_ms=st.mean(x))
    if key=='llm':
        fields['ttft_mean_ms']=st.mean(r['start_ms']-r['release_ms']+r['first_ms'] for r in rows)
        fields['decode_tps']=15000/st.mean(r['end_ms']-r['start_ms']-r['first_ms'] for r in rows)
    return {k:round(v,4) if type(v)==float else v for k,v in fields.items()}

def report(path):
    rows=read(path)
    trials=defaultdict(list)
    pooled=defaultdict(list)
    arrivals=defaultdict(list)
    content=defaultdict(set)
    events=[]
    for r in rows:
        t,m,k=r['trial'],r['mode'],r['task']
        if m=='solo':
            continue
        trials[t,m,k].append(r)
        pooled[m,k].append(r)
        arrivals[t].append((k,r['id'],r['release_ms']))
        content[k].add(r['output'] or r['checksum'])
        events.append(dict(name=k,cat=m,ph='X',pid=int(t),tid=k,ts=r['start_ms']*1000,
                           dur=(r['end_ms']-r['start_ms'])*1000,
                           args=dict(mode=m,lat_ms=r['lat'],id=r['id'])))
    assert arrivals and len(set(map(tuple,arrivals.values())))==1, "unmatched request traces"
    assert set(content)=={'policy','vision','asr','llm'}
    for t in arrivals:
        seq=[(k,i) for k,i,_ in arrivals[t]]
        assert len(set(seq))==len(seq)
        for task in content:
            ids=sorted(int(i) for key,i in seq if key==task)
            assert ids and ids==list(range(len(ids)))
    for key in ('policy','vision','asr','llm'):
        print(key,'distinct outputs or sampled checksums:',len(content[key]))
    print('ASR:',sorted(content['asr']))
    out=path.parent
    for file,values in [('summary.csv',[dict(mode=m,task=k,**metrics(x)) for (m,k),x in pooled.items()]),
                        ('trials.csv',[dict(trial=t,mode=m,task=k,**metrics(x)) for (t,m,k),x in trials.items()])]:
        with open(out/file,'w',newline='',encoding='utf8') as f:
            w=csv.DictWriter(f,fieldnames=list(values[0]))
            w.writeheader()
            w.writerows(values)
    (out/'trace.json').write_text(json.dumps({'traceEvents':events},separators=(',',':')))
    print((out/'summary.csv').read_text())
if __name__=='__main__':
    report(Path(sys.argv[1] if len(sys.argv)>1 else 'requests.csv'))
