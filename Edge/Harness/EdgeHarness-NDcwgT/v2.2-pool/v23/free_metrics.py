import csv,json,sys
import numpy as np
from pathlib import Path
base=Path(__file__).parent
with (base/'free_metrics.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow('run trial passed err_mm wait_ms hits ctrl_p99_ms max_gap_ms late_over5 cpu_cores sync_ok unmatched frames choices'.split())
    for run in sys.argv[1:]:
        d=base/run
        for row in json.loads((d/'steps.json').read_text()):
            t=row['trial']
            system,sync,*_=csv.reader((d/(t+'.load')).open())
            seq=np.loadtxt(d/(t+'.timing'))*1000
            n=len(np.load(d/(t+'.npy')))
            assert n==300 and len(seq)==2400 and len(row['choices'])==3
            assert int(sync[2])+int(sync[3])==2880
            w.writerow([run,t,row['ok'],row.get('err',''),5*row.get('wait_ticks',0),
                row.get('hits',''),row['control_p99'],row['control_max'],
                int(sum(seq-np.arange(2400)*5>5)),system[3],sync[2],sync[3],n,row['choices']])
