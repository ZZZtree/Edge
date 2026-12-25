from pathlib import Path
import csv,json,numpy as np
root=Path(__file__).parent
with (root/'threads.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['run','trial','process','tid','role','cpu_ms','avg_core_pct','peak_core_pct'])
 for d in sorted(root.iterdir()):
  if not d.is_dir() or not (d/'231-G.timing').exists():continue
  samples=[json.loads(line) for line in (root/(d.name+'.jsonl')).read_text().splitlines()]
  for s in json.loads((d/'23-G.json').read_text(encoding='utf8'))['steps']:
   a=[x for x in samples if 0<=x['time']-s['start']<12 and 'sim' in x and 'worker' in x]
   for proc in ['sim','worker']:
    for tid in a[0][proc]['ticks']:
     diffs=[((y[proc]['ticks'][tid]-x[proc]['ticks'][tid])/100,y['time']-x['time']) for x,y in zip(a,a[1:]) if tid in x[proc]['ticks'] and tid in y[proc]['ticks']]
     if not diffs:continue
     t=sum(x for x,y in diffs)
     w.writerow([d.name,s['trial'],proc,tid,'main' if tid==min(a[0][proc]['ticks'],key=int) else 'thread',round(t*1000),round(100*t/sum(y for x,y in diffs),2),round(100*max(x/y for x,y in diffs),2)])
