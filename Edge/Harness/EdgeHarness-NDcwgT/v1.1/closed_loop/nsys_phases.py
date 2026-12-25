"""Join normalized Nsight GPU samples to timed closed-loop events. No CUDA traces required."""
from pathlib import Path
import csv, sys, sqlite3, statistics, bisect
from score import read, write, need

def phases(root, db):
    origin=int((root/'epoch_ns').read_text())
    conn=sqlite3.connect('file:'+str(db.resolve())+'?mode=ro',uri=True)
    data={}
    for mid,name in conn.execute("select metricId,metricName from TARGET_INFO_GPU_METRICS"):
        if '[Throughput %]' in name and name.startswith(('GPU Active ', 'SMs Active ', 'Tensor Active ', 'SM Issue ', 'Sync Copy ', 'Async Copy ')):
            t,v=zip(*conn.execute("select timestamp,value from GPU_METRICS where metricId=? order by timestamp",(mid,)))
            data[name.split(' [')[0].replace(' ','_')]=(t,v)
    need('SMs_Active' in data,'SMs Active unavailable')
    rows=[]
    for trial in read(root/'ledger.csv'):
        base=origin+round(float(trial['mono_start'])*1e9)
        brain,=[e for e in read(root/trial['trial']/'events.csv') if e['lane']=='brain']
        first=float(brain['start_ms'])
        ttft=first+float(brain['value'])
        last=float(brain['end_ms'])
        for phase,start,end in [('other_before',0,first),('prefill',first,ttft),('decode',ttft,last),('other_after',last,float(trial['duration_ms']))]:
            if end<=start:continue
            row=dict(mode=trial['mode'],trial=trial['trial'],phase=phase,start_ms=start,end_ms=end)
            for name,(t,v) in data.items():
                a=bisect.bisect_left(t,base+round(start*1e6))
                b=bisect.bisect_left(t,base+round(end*1e6))
                row[name]=round(statistics.mean(v[a:b]),5) if b>a else ''
                if name=='SMs_Active':
                    row['samples']=b-a
                    row['max_gap_ms']=round(max(y-x for x,y in zip([base+round(start*1e6)]+list(t[a:b]),list(t[a:b])+[base+round(end*1e6)]))/1e6,3)
            rows.append(row)
    write(root/'nsys_phases.csv',rows)

if __name__=='__main__':
    phases(Path(sys.argv[1]),Path(sys.argv[2]))
