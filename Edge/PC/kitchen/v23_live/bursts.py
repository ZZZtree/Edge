"""Descriptive 200 ms window, all late samples remain in totals."""
import csv,json,sys,numpy as np
from pathlib import Path
base=Path(__file__).parent
with (base/'bursts.csv').open('w',newline='') as out:
 w=csv.writer(out)
 w.writerow('run trial all_gt5 first200ms_gt5 later_gt5 max_ms max_step sim_peak_threads worker_peak_threads sim_peak_RSS_KiB'.split())
 for name in sys.argv[1:]:
  d=base/name
  data=[json.loads(s) for s in d.with_suffix('.jsonl').read_text().splitlines()]
  for row in json.loads((d/'steps.json').read_text()):
   t=row['trial']
   delays=np.loadtxt(d/(t+'.timing'))*1000-np.arange(2400)*5
   samples=[s for s in data if 0<=s['time']-row['start']<12]
   def peak(group,key):return max(s[group][key] for s in samples)
   w.writerow([name,t,int(sum(delays>5)),int(sum(delays[:40]>5)),int(sum(delays[40:]>5)),round(max(delays),3),int(delays.argmax()+1),peak('sim','Threads'),peak('worker','Threads'),peak('sim','VmRSS')])
