"""Compare matching physical trajectories only. All timings in ms."""
from pathlib import Path
import csv,sys,json
import numpy as np
import analyze_stack as analysis
root=Path(__file__).parent
def summarize(name):
    d=root/name
    allrows=list(analysis.calc(d))
    steps=json.loads((d/'steps.json').read_text(encoding='utf8'))
    assert all(r['ok'] and r['missing']==r['invalid']==0 for r in allrows)
    assert len(allrows)==len(steps)
    seq=np.array([np.loadtxt(d/(s['trial']+'.timing'))*1000 for s in steps])
    delay=seq-np.arange(2400)*5
    frames=analysis.read(d/'frames.csv')
    lat=np.array([(float(r['end'])-float(r['due']))*1000 for r in frames])
    def mean(k):return np.mean([x[k] for x in allrows])
    def total(k):return sum(x[k] for x in allrows)
    return dict(name=name,segments=len(steps),frames=len(lat),cpu=mean('cores'),copy_MB_s=mean('copy_MB_s'),
      unmatched=total('unmatched'),sensor_worst_p99=max(x['sensor99'] for x in allrows),
      late99=np.percentile(delay,99),late_over5=int((delay>5).sum()),
      control99=np.percentile(np.diff(seq),99),vision99=np.percentile(lat,99),
      miss40=int((lat>40).sum()),decision=mean('decision_ms'),plan=mean('planning_ms'),
      gpu=mean('gpu_pct'),ram=max(x['ram_max'] for x in allrows))
names=sys.argv[1:] or ['copy3','cycle3']
rows=[summarize(n) for n in names]
for a,b in zip(names,names[1:]):
    da,db=root/a,root/b
    fs=sorted(da.glob('*.npy'))
    assert len(fs)==len(list(db.glob('*.npy')))
    for f in fs:assert np.array_equal(np.load(f),np.load(db/f.name))
    assert [r['choice'] for r in analysis.read(da/'language.csv')]==[r['choice'] for r in analysis.read(db/'language.csv')]
with (root/('compare_'+'_'.join(names)+'.csv')).open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
for r in rows:print(*[round(float(v),4) if type(v)!=str else v for v in r.values()])
